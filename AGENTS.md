# CountCheck

A aplicação confere a quantidade de caixas visíveis em uma bancada contra um pedido de compra. A interface é em português do Brasil. Antes de alterar código, leia o [README](README.md), o [guia de operação](docs/operacao.md) e as instruções específicas da pasta que vai editar.

## Instalação para um operador

1. Confira o estado do Git e os serviços em execução com `git status --short` e `docker compose ps`. Preserve o arquivo `.env` existente e o volume `receiving`. Um checkout limpo funciona sem criar `.env`.
2. Na raiz, rode `docker compose config --quiet` e `docker compose up -d --build`. Aguarde o serviço `api` ficar saudável. Valide `curl -fsS http://localhost:3081/api/health`. Se a porta estiver ocupada, use a variável `PORT` e ajuste os endereços de teste.
3. Abra o painel e confira a conexão. Uma instalação nova começa sem pedidos ou leituras. O operador escolhe **Selecionar pedido** para criar ou recuperar um pedido. O botão **JSON** permite a importação. Os controles de captura também podem iniciar o fluxo.
4. Confirme a unidade de cada linha do pedido e o posicionamento da câmera. Use fotos autorizadas e o receptor local ao validar. Aponte `WEBHOOK_URL` para o sistema de destino apenas quando solicitado. Cada nova conferência válida pode enviar dados reais.
5. Ao entregar, informe o endereço usado, como reiniciar, qual destino recebeu os eventos e quais câmeras foram efetivamente testadas. Diferencie uma câmera simulada de um teste na doca.

## Mapa do código

- `web/app/page.tsx` monta o painel. `dialogs.tsx` contém os formulários, histórico e escolha de câmera. `use-inspection.ts` controla a sessão, as requisições e a liberação de mídia. `inspection.ts` define os contratos da interface.
- `web/next.config.ts` encaminha `/api/*`. Com Compose, o destino interno é `http://api:8000`. Para desenvolvimento local o destino padrão é `http://127.0.0.1:8000`. Mudanças no destino exigem novo build.
- `api/main.py` valida pedidos e imagens, lê RTSP, compara totais, controla estabilidade e entrega o evento. As tabelas SQLite são `orders`, `readings` e `events`. Mantenha os dados existentes ao alterar o esquema.
- `api/detector.py` prepara a entrada, executa o ONNX e elimina detecções duplicadas. O modelo incluído tem pesos próprios. Se alterar o formato do tensor, atualize o decodificador, os testes e o guia na mesma mudança.
- `api/training/field.py` treina a rede atual com fotos de `photos.py` e cenas procedurais de `train.py`. Os [resultados e as fontes](docs/avaliacao.md) documentam as divisões. Use `evaluate.py` para medir anotações e `audit.py` para testar contagens locais sem eventos. A execução normal usa o arquivo versionado em `api/models/`. O ambiente de inferência dispensa PyTorch.
- A página de apresentação, os vídeos e as fotos da campanha ficam fora do Git. Os exemplos do README servem apenas para leitura e testes explícitos. O aplicativo nunca deve carregar um pedido ou disparar um evento ao abrir.

## Regras de negócio

- Uma unidade representa uma caixa. O total esperado é a soma de `items[].quantity`. O SKU é um dado declarado pelo comprador. Não atribua um SKU a uma detecção.
- Conte apenas as caixas visíveis no quadro atual. `delta = counted - expected`. Falta é negativa, sobra é positiva. Mostre aprovação somente com leitura estável e diferença zero.
- O detector recebe apenas pixels. Não derive resultados do nome do arquivo, da quantidade esperada, da origem da captura ou do número do pedido.
- `web/app/photo.tsx` reduz JPEGs grandes e recorta o lote no navegador. Fechar o recorte não deve iniciar uma conferência. A API recebe apenas a imagem escolhida. Preserve `review_recommended` e `review_count` nas respostas e eventos. As marcações em amarelo pedem revisão. A ausência de avisos não comprova a contagem.
- Reutilize o UUID em quadros da mesma sessão. Uma foto exige uma leitura e o vídeo exige três totais iguais consecutivos. Alertas repetidos são suprimidos até uma mudança estável. Uma tentativa de webhook com falha deve aparecer como falha.
- Não exponha URLs com credenciais. O endereço RTSP vem do ambiente do servidor. Preserve o vínculo local da porta do Compose. Nenhum controle de acesso está implementado para uma exposição pública.

## Desenvolvimento e verificação

Na raiz, com Python 3.11 e Node.js 24, execute em ambiente isolado.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r api/tests/requirements.txt
.venv/bin/python -m pytest -q api/tests
npm --prefix web ci
npm --prefix web run check
npm --prefix web run build
```

Para desenvolvimento, execute `.venv/bin/python -m uvicorn api.main:app --reload --reload-dir api` e `npm --prefix web run dev` em terminais separados. A API escuta em 8000 e a interface em 3000. O Compose injeta as variáveis da raiz. Fora dele, exporte as variáveis necessárias no terminal do backend.

Ao modificar o fluxo completo, inicie uma instalação isolada com `PORT=3281 WEBHOOK_URL= RTSP_URL= docker compose -p countcheck-check up -d --build`. Confira cadastro, importação inválida, persistência ao recarregar, contagem menor, igual e maior, marcações, histórico, permissão de câmera negada e encerramento da captura. Finalize com `docker compose -p countcheck-check down`. Revise `git status --short` e os links do README. Nunca inclua bancos operacionais, credenciais ou capturas sensíveis no repositório.
