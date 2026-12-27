# Como o CountCheck se saiu em fotos reais

O detector acertou o total em **44 de 121 fotos**. Em 34 delas, todas as marcações correspondiam às caixas anotadas. Nas outras 10, o total coincidiu apesar de erros de localização, caixas omitidas ou marcações sem par. Use o CountCheck como auxílio à conferência. Mantenha a revisão humana antes de lançar a entrada no estoque.

## Comparação no conjunto de teste

As duas versões receberam os mesmos arquivos originais, com a orientação EXIF aplicada e `CONFIDENCE=0.55`. O pedido, o nome do arquivo e a quantidade anotada ficam fora da inferência. Uma imagem com muitas caixas pesa mais nas medidas por caixa. Para a contagem exata e o erro médio, cada foto tem o mesmo peso.

| Medida | Anterior | Atual |
| --- | ---: | ---: |
| Fotos com o total correto | 11/121 | 44/121 |
| Fotos com todas as caixas corretas e nenhuma marcação extra | 0/121 | 34/121 |
| Erro absoluto médio em caixas por foto | 15,69 | 3,45 |
| Caixas localizadas entre 1.981 anotações | 19 | 1.537 |
| Total de marcações | 91 | 2.038 |
| Precisão das marcações | 20,88% | 75,42% |
| Cobertura das anotações | 0,96% | 77,59% |
| F1 | 1,83% | 76,49% |

O [avaliador](../api/training/evaluate.py) ordena as previsões por pontuação. Cada previsão pode corresponder a uma única anotação ainda livre, com interseção sobre união (IoU) de pelo menos 0,50. Ele usa o melhor par disponível. A precisão divide os pares corretos pelas marcações. A cobertura divide esses mesmos pares pelas anotações. O F1 é a média harmônica das duas medidas.

| Ambiente | Fotos | Anotações | Pares corretos | Total exato antes → agora | Erro absoluto médio antes → agora |
| --- | ---: | ---: | ---: | ---: | ---: |
| Câmara fria, caixas próximas de cores e tamanhos variados | 14 | 67 | 59 | 3 → 7 | 2,86 → 0,79 |
| Paletes, inclusive com filme plástico | 31 | 1.108 | 895 | 0 → 6 | 35,10 → 8,35 |
| Prateleiras altas, enquadramento inclinado e distante | 16 | 740 | 552 | 0 → 1 | 44,63 → 5,50 |
| Base externa com embalagens variadas, abertas ou impressas | 60 | 66 | 31 | 8 → 30 | 0,93 → 0,98 |

**Limitações importantes**

- As anotações públicas podem omitir volumes. Uma foto de paletes contém caixas visíveis e nenhuma anotação. As 46 marcações da versão atual nessa foto entram como erros, sem correção posterior da referência. Existem cenas vizinhas da mesma instalação e vistas semelhantes. O resultado não representa 121 docas independentes.
- A base externa foi reservada integralmente para teste. O erro médio nela subiu um pouco, apesar do aumento no número de fotos com total correto. A transferência para outras embalagens ainda é limitada.
- A maior dificuldade operacional são pilhas densas, reflexos de plástico e caixas de outros pedidos ao fundo. Use **Recortar foto** para delimitar o lote. Caixas ocultas não podem ser verificadas. Em lotes fracionados, use a quantidade esperada da parte fotografada. O sistema não acumula quadros.
- Em um teste separado da API em Docker, 118 arquivos entraram diretamente. Três fotos de 48 MP precisaram de redução. As 121 contagens coincidiram com a avaliação offline. O receptor local respondeu HTTP 204. A interface também foi testada com os três JPEGs originais de 48 MP.
- O aviso de revisão apareceu em 100 de 121 leituras pela API. **Cinco das 77 divergências com as anotações não geraram esse aviso**. O aviso é uma heurística de enquadramento e pontuação. Não use sua ausência para autorizar movimentação automática de estoque.

## Fontes e divisão dos dados

| Fonte | Treino | Validação | Teste | Crédito e condições indicadas pela fonte |
| --- | ---: | ---: | ---: | --- |
| [Warehouse Box Count](https://www.kaggle.com/datasets/sampreetvaidya/warehouse-box-count), v1 | 298 | 28 | 14 | Sampreet Vaidya, ENSF Final Project (2). O catálogo indica [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0) e o arquivo README.dataset.txt indica [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). |
| [Warehouse Delivery Box Detection Dataset](https://www.kaggle.com/datasets/zoya77/warehouse-delivery-box-detection-dataset), v2 | 370 | 36 | 47 | Developer, zoya77. [CC0](https://creativecommons.org/publicdomain/zero/1.0/) no catálogo. |
| [Cardboard Object Detection](https://www.kaggle.com/datasets/dataclusterlabs/cardboard-object-detection), v1 | 0 | 0 | 60 | DataCluster Labs. [CC0](https://creativecommons.org/publicdomain/zero/1.0/) no catálogo. |

A primeira base mantém a divisão original. Parte dos 298 arquivos de treino corresponde a variações de uma mesma foto. A segunda exclui a série `180_`, que inclui tambores. O [preparo](../api/training/photos.py) reserva as sequências 1667, 1791 e 1772 e os índices 125 a 149 de prateleiras para teste. A sequência 1655 e os índices 200 a 224 ficam na validação. Não houve arquivos idênticos em bytes entre as divisões.

O treino começou com pesos aleatórios. As 668 entradas de treino foram combinadas com cenas procedurais. As transformações incluem conversão de polígonos em retângulos, redimensionamento, recorte, reflexão, rotação, variação de luz, desfoque e ruído. As 64 imagens de validação orientaram a escolha da rede e das escalas. Nelas, o modelo final obteve F1 de 84,48% e erro absoluto médio de 2,67 caixas. As 121 fotos de teste ficaram fora dos ajustes. A [MIT](../LICENSE) cobre o código e os pesos próprios. Os arquivos das bases têm condições próprias e não são distribuídos no repositório.

## Reproduzir a medição

Execute na raiz com Python 3.11. Baixe os três ZIPs das versões indicadas acima, sem extrair. Salve-os como `.local/field/sampreetvaidya.zip`, `.local/field/zoya77.zip` e `.local/field/dataclusterlabs.zip`. Os comandos de avaliação leem os arquivos originais e não disparam webhooks.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r api/requirements.txt
mkdir -p .local/field
CONFIDENCE=0.55 .venv/bin/python -m api.training.evaluate .local/field --split valid --output .local/field/valid.json
CONFIDENCE=0.55 .venv/bin/python -m api.training.evaluate .local/field --split test --output .local/field/test.json
```

O relatório JSON contém as métricas, as referências e as previsões por arquivo. A coluna anterior registra a medição do detector sintético original, arquivado localmente. O sistema distribuído inclui somente a versão atual.

| Modelo | SHA-256 do ONNX |
| --- | --- |
| Anterior | `e775cabb4651b7e78fd59c93c67ff7bd7221b9a66c280725cf0f817266c62697` |
| Atual | `9265d0bb4e4e120630fcb342769b2355c880b6afd7e22012e370f260366310d2` |

Para medir o desempenho com a sua câmera e com suas próprias embalagens, use o [teste local por CSV](operacao.md#medir-com-fotos-da-sua-doca).
