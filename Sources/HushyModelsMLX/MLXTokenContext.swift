import Foundation
import MLX
import MLXLMCommon
import MurmurCore

/// `TokenStepModel` over an MLX model and one KV cache (a copy of a cached instruction prefix,
/// or a fresh cache). Lives entirely inside `MLXEngine`'s isolation; `MLXArray`s never escape.
final class MLXTokenContext: TokenStepModel {
    private let model: any MLXLMCommon.LanguageModel
    private let cache: [KVCache]
    private(set) var fedTokens = 0
    /// Measurement only (`murmur-eval intent-app --ab argmax`): false masks every row on the CPU first, as before.
    private let reusesArgmax: Bool
    /// Where a sampled pick draws its randomness (`SampleSeed`); nil for a greedy call.
    private let sampleSeed: SampleSeed?

    init(model: any MLXLMCommon.LanguageModel, cache: [KVCache], reusesArgmax: Bool = true, sampleSeed: SampleSeed? = nil) {
        self.model = model
        self.cache = cache
        self.reusesArgmax = reusesArgmax
        self.sampleSeed = sampleSeed
    }

    /// The row's unmasked argmax is evaluated with the forward pass. A greedy pick the grammar allows is that token
    /// (`MLXRowDistribution`), so most steps need no mask on the GPU and no second evaluation. Same token as masking
    /// first: argmax returns the first maximum, and masking only lowers other entries.
    func append(_ tokens: [Int]) throws -> any NextTokenDistribution {
        guard !tokens.isEmpty else { throw LanguageModelError.malformedOutput("empty prompt") }
        guard reusesArgmax else { return try appendMaskingFirst(tokens) }
        let (row, best) = try withError {
            let output = model(MLXArray(tokens.map(Int32.init))[.newAxis], cache: cache)
            let row = output[0, -1].asType(.float32)
            let best = argMax(row)
            eval(row, best)
            return (row, best.item(Int.self))
        }
        fedTokens += tokens.count
        return MLXRowDistribution(logits: row, unmaskedBest: best, sampleKey: sampleSeed?.key(position: fedTokens))
    }

    private func appendMaskingFirst(_ tokens: [Int]) throws -> any NextTokenDistribution {
        let logits = try withError {
            let output = model(MLXArray(tokens.map(Int32.init))[.newAxis], cache: cache)
            let row = output[0, -1].asType(.float32)
            eval(row)
            return row
        }
        fedTokens += tokens.count
        return MLXDistribution(logits: logits, sampleKey: sampleSeed?.key(position: fedTokens))
    }
}

struct MLXDistribution: NextTokenDistribution {
    let logits: MLXArray
    /// The PRNG key a sampled pick uses (`SampleSeed`); nil draws from MLX's global generator, seeded from the clock.
    var sampleKey: MLXArray? = nil

    func choose(mask: [Int32]?, grammarVocabSize: Int, temperature: Float?) -> Int {
        var scores = logits
        if let mask {
            scores = scores + Self.additiveMask(mask, grammarVocabSize: grammarVocabSize, logitCount: logits.dim(0))
        }
        if let temperature, temperature > 0 {
            return categorical(scores / MLXArray(temperature), key: sampleKey).item(Int.self)
        }
        return argMax(scores).item(Int.self)
    }

    static func additiveMask(_ mask: [Int32], grammarVocabSize: Int, logitCount: Int) -> MLXArray {
        MLXArray(additiveMaskValues(mask, grammarVocabSize: grammarVocabSize, logitCount: logitCount))
    }

    /// 0 for allowed tokens, -inf elsewhere (including logits beyond the grammar vocabulary).
    static func additiveMaskValues(_ mask: [Int32], grammarVocabSize: Int, logitCount: Int) -> [Float] {
        var values = [Float](repeating: -.infinity, count: logitCount)
        let limit = min(grammarVocabSize, logitCount)
        for (word, bits) in mask.enumerated() where bits != 0 {
            var remaining = UInt32(bitPattern: bits)
            while remaining != 0 {
                let index = word * 32 + remaining.trailingZeroBitCount
                if index < limit { values[index] = 0 }
                remaining &= remaining - 1
            }
        }
        return values
    }
}

/// The randomness of one sampled call, fixed by what was asked: the same prompt gets the same sampled answer on every
/// run, whatever else the Mac is doing, as greedy calls do. Each position draws from its own key, so a pick does not
/// depend on how many passes or rows came before it (speculation feeds several rows in one pass).
struct SampleSeed: Equatable {
    let value: UInt64
    /// Prompt tokens already in the cache before the context feeds its first token (a cached prefix, chunks fed
    /// ahead), so a key belongs to a position in the whole prompt whichever way the prompt reached the model.
    let fedBefore: Int

    /// FNV-1a over the call's whole prompt.
    init(prompt tokens: [Int], fedBefore: Int = 0) {
        var hash: UInt64 = 0xcbf2_9ce4_8422_2325
        for token in tokens {
            hash ^= UInt64(bitPattern: Int64(token))
            hash = hash &* 0x0000_0100_0000_01b3
        }
        value = hash
        self.fedBefore = fedBefore
    }

    /// The key for the token chosen after the context has fed `position` tokens.
    func key(position: Int) -> MLXArray {
        MLXRandom.key(value &+ UInt64(max(0, fedBefore + position)))
    }
}
