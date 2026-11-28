+++
title = "NVIDIA TensorRT-LLM: Quantization"
source_url = "https://nvidia.github.io/TensorRT-LLM/1.3.0rc14/features/quantization.html"
source_version = "TensorRT-LLM 1.3.0rc14"
models = []
+++

## quantization

### en

Quantization lowers the numerical precision of weights and, depending on the method, activations. This can reduce memory use in inference. The available formats and kernels depend on the GPU and runtime. A quantized checkpoint alone does not determine the memory required for the full request.

### pt

A quantização reduz a precisão numérica dos pesos e, dependendo do método, das ativações. Isso pode reduzir o consumo de memória na inferência. Os formatos e kernels disponíveis dependem da GPU e do runtime. O checkpoint quantizado sozinho não determina a memória necessária para executar uma solicitação completa.

## memory

### en

Account for both model weights and the key-value (KV) cache when sizing transformer inference. The cache keeps attention state for tokens and grows with the amount of context kept by the runtime. Depending on software and hardware, cache precision can be configured separately from weight precision.

### pt

Considere os pesos do modelo e o cache de chaves e valores (KV) ao dimensionar a inferência de um transformer. O cache guarda o estado da atenção para os tokens e cresce com o contexto mantido pelo runtime. Dependendo do software e do hardware, a precisão do cache pode ser configurada separadamente da precisão dos pesos.
