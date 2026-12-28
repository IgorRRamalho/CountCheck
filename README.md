<p align="center">
  <a name="top" href="#pedido-4081"><img src="docs/readme/countcheck.svg" width="100%" alt="CountCheck — a bancada passa de 10 para 12 caixas e completa o pedido"></a>
</p>

<h1 align="center">Contagem de caixas com visão computacional</h1>

<p align="center">
  O <strong>CountCheck</strong> é um sistema open source para conferência de mercadorias no recebimento.<br>
  Use uma foto, webcam ou câmera RTSP para ver quantas caixas faltam ou sobram no pedido.
</p>

<p align="center">
  <a href="#pedido-4081"><img src="docs/readme/demo.svg" alt="Ver demonstração"></a>
  <a href="#rodar-com-docker"><img src="docs/readme/docker.svg" alt="Rodar com Docker Compose"></a>
  <a href="#api-e-webhook"><img src="docs/readme/api.svg" alt="Usar a API e configurar o webhook"></a>
  <a href="LICENSE"><img src="docs/readme/mit.svg" alt="Licença MIT"></a>
</p>

<p align="center">
  <a href="#conferir-uma-entrega">Conferir uma entrega</a> ·
  <a href="#como-funciona">Como funciona</a> ·
  <a href="#contribuir">Contribuir</a> ·
  <a href="AGENTS.md">Guia para IA</a> ·
  <a href="docs/README.en.md"><strong>English</strong></a>
</p>

## Pedido 4081

O pedido é de **12 caixas**. A primeira foto mostra **10**. Abra as etapas abaixo para acompanhar a conferência.

![Painel do CountCheck com dez caixas numeradas em verde e o aviso “Faltam 2 caixas”](docs/readme/recebimento-10.jpg)

<details>
<summary><strong>＋ Adicionar uma caixa</strong> · Ver a segunda leitura</summary>

**11 de 12.** Ainda falta uma caixa. A API registra uma nova divergência com `delta: -1`.

![A décima primeira caixa aparece na última fileira e o painel informa que falta uma](docs/readme/recebimento-11.jpg)

</details>

<details>
<summary><strong>＋ Adicionar a última caixa</strong> · Ver o resultado e o webhook</summary>

**12 de 12.** A contagem bate com o pedido. O painel mostra **Recebimento aprovado** e o receptor local confirma a entrega do evento com HTTP 204.

![Doze caixas detectadas, contagem completa e confirmação do webhook local](docs/readme/recebimento-12.jpg)

Trecho do evento de aprovação enviado pela API.

```json
{
  "order_id": "4081",
  "supplier": "Distribuidora Horizonte",
  "expected": 12,
  "counted": 12,
  "delta": 0,
  "source": "upload",
  "status": "approved"
}
```

</details>

## Rodar com Docker

Com Docker e Compose instalados, clone ou baixe este repositório. O [modelo ONNX](api/models/cartons.onnx) já vem incluído e roda na CPU. Inicie os serviços na pasta do [docker-compose.yml](docker-compose.yml).

```sh
docker compose up -d --build
```

Para testar com o receptor local, deixe `WEBHOOK_URL` vazia. Se já houver um destino externo configurado, ele também receberá os eventos de teste.

1. Abra [localhost:3081](http://localhost:3081) e aguarde **API online**.
2. Em **JSON → Importar arquivo**, escolha [docs/readme/4081.json](docs/readme/4081.json) e clique em **Salvar e selecionar**.
3. Clique em **Enviar foto** e escolha [docs/readme/10-caixas.png](docs/readme/10-caixas.png). Essa imagem dos [testes da API](api/tests/test_countcheck.py) usa formas simples. O painel deve marcar 10 caixas e mostrar **Faltam 2 caixas**.
4. Abra **Histórico** e selecione uma leitura para ver o JSON e a resposta do webhook.

> [!TIP]
> **Quer testar uma sobra?** Crie outro pedido com um número diferente e 9 caixas. Envie a mesma imagem de teste. O painel deve mostrar **Sobra 1 caixa**.

Para parar, use `docker compose down`. Para iniciar novamente, use `docker compose up -d`. Os pedidos e o histórico ficam no volume `receiving` do Compose.

## Conferir uma entrega

Clique em **Selecionar pedido**. Em **Novo pedido**, preencha o número, o fornecedor, o SKU e o total de caixas por item. Use **Adicionar item** para incluir outros SKUs. Em **Salvos**, busque um pedido pelo número ou fornecedor.

| Entrada | Como usar |
| --- | --- |
| Foto | Clique em **Enviar foto**. O painel reduz JPEGs grandes de até 32 MiB. Para PNG ou WebP estático, use até 8 MiB e 20 megapixels. |
| Webcam | Escolha **Usar câmera → Webcam deste dispositivo** e permita o acesso. |
| Câmera IP | Configure `RTSP_URL` e escolha **Usar câmera → Câmera RTSP**. |

Se houver caixas de outros pedidos ao fundo, escolha **Recortar foto** antes do envio, delimite o lote e clique em **Contar nesta área**. Só o recorte segue para a API.

Uma foto gera um evento na primeira leitura. Com a câmera, o CountCheck espera **três contagens iguais seguidas** antes de enviar o resultado.

> [!IMPORTANT]
> A aprovação confirma apenas a **quantidade total de caixas**. O detector não lê etiquetas nem identifica o SKU ou o conteúdo. Fotografe o lote de cima, separe as caixas e revise as marcações, principalmente as tracejadas em amarelo. Em [121 fotos reais](docs/avaliacao.md), o total bateu em 44. Mantenha a revisão humana antes de dar entrada no estoque.

<details>
<summary><strong>Montar um pedido com dois SKUs</strong></summary>

No [pedido de exemplo](docs/readme/4081.json), cada unidade de `quantity` representa uma caixa. O CountCheck soma 8 médias e 4 grandes. Uma entrega com 6 de cada tamanho também passaria na contagem, mesmo com a distribuição errada.

```json
{
  "id": "4081",
  "supplier": "Distribuidora Horizonte",
  "items": [
    { "sku": "CX-KRAFT-M", "quantity": 8 },
    { "sku": "CX-KRAFT-G", "quantity": 4 }
  ]
}
```

O `id` aceita de 1 a 32 caracteres entre letras de A a Z, maiúsculas ou minúsculas, números, hífens e sublinhados. O pedido aceita de 1 a 100 itens, com `quantity` inteira entre 1 e 9999. Os campos `supplier` e `sku` aceitam de 1 a 80 caracteres.

</details>

<details>
<summary><strong>Configurar câmera RTSP, webhook, porta e confiança</strong></summary>

Na raiz, crie um arquivo `.env` a partir de [.env.example](.env.example). Se já existir, edite-o. Depois aplique as mudanças com `docker compose up -d`.

| Variável | Uso |
| --- | --- |
| `PORT` | Porta local do painel e da API. Padrão `3081`. |
| `RTSP_URL` | Endereço de uma câmera autorizada acessível pelo contêiner da API. Opcional. |
| `WEBHOOK_URL` | Destino HTTP para eventos de fotos e câmeras. Opcional. |
| `CONFIDENCE` | Confiança mínima para detectar uma caixa. Use um valor maior que 0 e menor que 1. Padrão `0.55`. |

Mantenha as credenciais no `.env`. O Compose publica o painel em `127.0.0.1`. A API não exige autenticação.

</details>

## API e webhook

Com o projeto em execução, rode o comando na raiz do repositório. Ele usa `curl` e `uuidgen` para enviar a imagem de teste e o [pedido 4081](docs/readme/4081.json) como `multipart/form-data`.

```sh
curl -fsS http://localhost:3081/api/inspect \
  -F 'order=<docs/readme/4081.json' \
  -F "session=$(uuidgen)" \
  -F 'source=upload' \
  -F 'image=@docs/readme/10-caixas.png'
```

A imagem de teste produz o primeiro resultado da tabela. Para testar outra foto, altere o caminho após `image=@`. O campo `delta` mostra a diferença entre as caixas detectadas e as 12 esperadas.

| Caixas | `delta` | `status` |
| ---: | ---: | --- |
| 10 | −2 | `mismatch` |
| 12 | 0 | `approved` |
| 13 | +1 | `mismatch` |

<details>
<summary><strong>Cadastrar pedidos e consultar as rotas da API</strong></summary>

A rota de conferência usa o JSON enviado com a foto. Para salvar o pedido e encontrá-lo no painel, envie o mesmo arquivo à rota de cadastro.

```sh
curl -fsS http://localhost:3081/api/orders \
  -H 'Content-Type: application/json' \
  --data-binary @docs/readme/4081.json
```

Um número já cadastrado com dados diferentes retorna HTTP 409. Use outro número para um novo pedido.

| Rota | Resultado |
| --- | --- |
| `GET /api/health` | Detector, confiança mínima, destino do webhook e indicação de RTSP configurado |
| `GET /api/orders` | Lista de pedidos salvos |
| `POST /api/orders` | Cadastro de pedido de compra |
| `POST /api/inspect` | Contagem, diferença, marcações, tempo de inferência e evento, quando houver |
| `GET /api/history` | Até 100 eventos, do mais recente para o mais antigo |
| `GET /api/rtsp` | Um quadro JPEG da câmera configurada no servidor |

- `boxes` contém as coordenadas `x`, `y`, `w`, `h` em frações da imagem e a pontuação de cada detecção. O campo `review` de cada caixa pode ser `edge`, `small`, `weak` ou `null`.
- A resposta e o webhook incluem `review_recommended` e `review_count`. Um total igual ao pedido pode exigir revisão. O status `approved` indica apenas igualdade. Na API direta, o limite é de 8 MiB e 20 megapixels.
- Use o mesmo UUID de `session` nos quadros de uma câmera. Com `source=webcam` ou `source=rtsp`, a API espera três leituras consecutivas com a mesma fonte, pedido e total para marcar `stable: true`.
- `event` vale `null` enquanto a leitura não se estabiliza ou repete o último resultado enviado na sessão.

</details>

<details>
<summary><strong>Receber eventos em outro sistema</strong></summary>

Defina `WEBHOOK_URL` no `.env` e execute `docker compose up -d`. Para `upload`, `webcam` e `rtsp`, a API envia por HTTP POST o número do pedido, o fornecedor, os itens, os totais esperado e contado, a diferença, a origem, o status, o ID do evento e o horário UTC. A foto fica fora do envio. Sem URL externa, a API usa o receptor local.

Consulte **Histórico** para ver `target`, `http` e `delivered`. Esses campos descrevem a entrega e ficam fora do JSON enviado. Uma falha de envio fica registrada sem nova tentativa automática.

</details>

## Como funciona

A interface em [Next.js](web/app/page.tsx) envia a imagem e o pedido ao [servidor FastAPI](api/main.py). O [detector](api/detector.py) usa ONNX Runtime na CPU. A API grava pedidos, eventos e o estado de cada sessão em SQLite.

```mermaid
flowchart TD
    B("Caixas detectadas")
    D("Total do pedido")
    B --> E{"Totais iguais?"}
    D --> E
    E -->|Sim| F["approved"]
    E -->|Não| G["mismatch"]
    F -->|Nova leitura estável| I("Webhook e histórico")
    G -->|Nova leitura estável| I
    classDef input fill:#112756,stroke:#6595ff,color:#ffffff
    class B,D,I input
    style E fill:#e9f0ff,stroke:#5379d4,color:#102248
    style F fill:#dcfce7,stroke:#16a34a,color:#14532d
    style G fill:#ffe4e6,stroke:#e11d48,color:#881337
```

O [treino em PyTorch](api/training/field.py) combina fotos reais anotadas e cenas sintéticas. As imagens ilustrativas do pedido 4081 foram geradas com ImageGen e ficaram fora do treino. Consulte os [resultados, as fontes e as limitações](docs/avaliacao.md) e [teste as fotos da sua doca](docs/operacao.md#medir-com-fotos-da-sua-doca) sem gerar eventos.

O [guia de operação](docs/operacao.md) explica como posicionar a câmera, ajustar a confiança, fazer backup do histórico e diagnosticar falhas.

## Contribuir

Encontrou uma caixa que ficou de fora ou foi contada duas vezes? Abra uma issue com o total esperado, o resultado observado, a fonte de imagem e o valor de `CONFIDENCE`. Compartilhe apenas imagens autorizadas, sem etiquetas legíveis ou dados pessoais.

Se mudar o detector, compare a mesma foto e o mesmo pedido antes e depois da alteração. Inclua os resultados no pull request.

<details>
<summary><strong>Testar a API e o detector ONNX</strong></summary>

Na raiz, use um ambiente virtual Python 3.11, a versão do [contêiner da API](api/Dockerfile). Os [testes](api/tests/test_countcheck.py) usam um banco temporário e um receptor HTTP local.

```sh
python -m pip install -r api/tests/requirements.txt
python -m pytest -q api/tests
```

</details>

<details>
<summary><strong>Verificar a interface em TypeScript</strong></summary>

Com Node.js e npm instalados, rode a verificação de tipos a partir da raiz. O [build do Docker](web/Dockerfile) usa Node.js 24.

```sh
cd web
npm ci
npm run check
```

</details>

<p align="center">
  <a href="LICENSE">Licença MIT</a> · <a href="docs/README.en.md">English</a> · <a href="#top">Voltar ao topo ↑</a>
</p>
