import Foundation
import MLX
import MLXLLM
import MLXLMCommon
import MLXNN
import Testing
@testable import HushyModelsMLX

/// A call's answer must depend only on its own adapter scope, never on which calls ran before it on the same loaded
/// model (2026-11-22: meeting notes changed with what had decoded first since load). Runs a tiny random Qwen3.5,
/// whose single-token decode goes through mlx-swift-lm's compiled traces like the shipping 4B, with a LoRA adapter
/// switched by `MLXEngine.setAdapter`.
@Suite("MLX calls repeat whatever ran before", .serialized)
struct MLXAdapterScopeTests {
    @Test("each call decodes in its own adapter scope, whichever scope decoded first since the model loaded",
          .enabled(if: MLXTestMetal.available))
    func scopeDoesNotLeakAcrossCalls() throws {
        let prompt = [3, 17, 42, 9, 28]
        // Two models with the same weights: one first decodes with the adapter on, the other with it off.
        let (onFirstModel, onFirstLayers) = try Self.tinyModelWithAdapter()
        MLXEngine.setAdapter(true, layers: onFirstLayers, model: onFirstModel)
        let onFresh = try Self.decode(onFirstModel, prompt: prompt)
        MLXEngine.setAdapter(false, layers: onFirstLayers, model: onFirstModel)
        let offAfterOn = try Self.decode(onFirstModel, prompt: prompt)

        let (offFirstModel, offFirstLayers) = try Self.tinyModelWithAdapter()
        MLXEngine.setAdapter(false, layers: offFirstLayers, model: offFirstModel)
        let offFresh = try Self.decode(offFirstModel, prompt: prompt)
        MLXEngine.setAdapter(true, layers: offFirstLayers, model: offFirstModel)
        let onAfterOff = try Self.decode(offFirstModel, prompt: prompt)

        #expect(onFresh.count == Self.steps + 1)
        #expect(Array(onFresh.dropFirst()) != Array(offFresh.dropFirst()), "the adapter changes the single-token steps")
        #expect(onAfterOff == onFresh, "a meeting call after a dictation decodes with the adapter on")
        #expect(offAfterOn == offFresh, "a dictation after a meeting call decodes with the adapter off")
    }

    @Test("a sampled call draws the same tokens on every run of the same prompt, and other tokens for another prompt",
          .enabled(if: MLXTestMetal.available))
    func sampledCallIsRepeatable() throws {
        let (model, _) = try Self.tinyModelWithAdapter()
        func sample(_ prompt: [Int]) throws -> [Int] {
            let context = MLXTokenContext(model: model, cache: try model.newCache(parameters: nil), sampleSeed: SampleSeed(prompt: prompt))
            var tokens: [Int] = []
            var pending = prompt
            for _ in 0..<12 {
                let token = try context.append(pending).choose(mask: nil, grammarVocabSize: 64, temperature: 1.5)
                tokens.append(token)
                pending = [token]
            }
            return tokens
        }
        let first = try sample([3, 17, 42, 9, 28])
        MLXRandom.seed(UInt64(Date().timeIntervalSince1970))  // what the clock-seeded global generator would do
        #expect(try sample([3, 17, 42, 9, 28]) == first)
        #expect(try sample([3, 17, 42, 9, 29]) != first)
    }

    static let steps = 4

    /// Sums of the logits of the prompt pass and of each single-token step (greedy, fixed), as exact bit patterns.
    static func decode(_ model: any MLXLMCommon.LanguageModel, prompt: [Int]) throws -> [UInt32] {
        let cache = try model.newCache(parameters: nil)
        var sums: [UInt32] = []
        var input = MLXArray(prompt.map(Int32.init))[.newAxis]
        for _ in 0...steps {
            let logits = model(input, cache: cache)[0, -1].asType(.float32)
            let next = argMax(logits)
            let sum = logits.sum()
            eval(next, sum)
            sums.append(sum.item(Float.self).bitPattern)
            input = MLXArray([Int32(next.item(Int.self))])[.newAxis]
        }
        return sums
    }

    /// Two GDN layers then a full-attention layer (the 4B's pattern, shorter), random weights, LoRA rank 4 on every
    /// projection with non-zero B so the adapter has an effect.
    static func tinyModelWithAdapter() throws -> (Qwen35TextModel, [LoRALayer]) {
        MLXRandom.seed(7)
        let json = """
            {"model_type":"qwen3_5_text","hidden_size":64,"num_hidden_layers":4,"intermediate_size":128,
             "num_attention_heads":4,"num_key_value_heads":2,"head_dim":16,"linear_num_value_heads":4,
             "linear_num_key_heads":2,"linear_key_head_dim":16,"linear_value_head_dim":16,"linear_conv_kernel_dim":4,
             "vocab_size":64,"full_attention_interval":4,"tie_word_embeddings":true,"rms_norm_eps":1e-6}
            """
        let configuration = try JSONDecoder().decode(Qwen35TextConfiguration.self, from: Data(json.utf8))
        let model = Qwen35TextModel(configuration)
        eval(model)
        let lora = LoRAConfiguration(numLayers: 4, loraParameters: .init(rank: 4, scale: 2))
        _ = try LoRAContainer.from(model: model, configuration: lora)
        let layers = model.namedModules().compactMap { $0.1 as? LoRALayer }
        for case let layer as Module in layers {
            guard let b = layer.parameters()["lora_b"], case .value(let zeros) = b else { continue }
            layer.update(parameters: ModuleParameters.unflattened(["lora_b": MLXRandom.normal(zeros.shape) * 0.5]))
        }
        eval(model)
        return (model, layers)
    }
}

/// Whether MLX can start its Metal device in this test process: `HUSHY_MLX_ARRAY_TESTS`, or an `mlx.metallib` beside the
/// test bundle's binary, where MLX looks first (`load_colocated_library`); `scripts/gate-swift-test.sh` puts one there.
/// Building an `MLXArray` without a metallib aborts the whole run, so a test that needs one is skipped instead.
enum MLXTestMetal {
    private final class Token {}

    static let available: Bool = {
        if ProcessInfo.processInfo.environment["HUSHY_MLX_ARRAY_TESTS"] != nil { return true }
        guard let binary = Bundle(for: Token.self).executableURL else { return false }
        return FileManager.default.fileExists(atPath: binary.deletingLastPathComponent().appendingPathComponent("mlx.metallib").path)
    }()
}
