# Operação e implantação local

O CountCheck foi pensado para uma estação de recebimento. O computador que executa o Compose precisa alcançar a câmera de rede e o receptor HTTP, quando configurados. O painel atende em `127.0.0.1`. A configuração padrão é para um computador de confiança, sem autenticação ou separação entre empresas.

## Instalar e verificar

Na raiz do projeto, com Docker e Compose, execute os comandos abaixo.

```sh
docker compose config --quiet
docker compose up -d --build
docker compose ps
curl -fsS http://localhost:3081/api/health
```

A primeira compilação precisa de acesso aos repositórios de pacotes e imagens Docker. Os pesos já estão em [cartons.onnx](../api/models/cartons.onnx). Com as imagens Docker construídas, a análise e o histórico funcionam localmente.

Abra [o painel](http://localhost:3081). Cadastre o pedido e escolha uma entrada. A API calcula uma leitura por foto. Para vídeo, o painel analisa quadros sucessivos enquanto a tela estiver aberta. Use **Parar câmera** para interromper a captura e manter a última leitura. **Retomar** inicia uma nova sessão. **Encerrar** limpa a conferência atual e preserva o histórico.

Para alterar os padrões, copie [.env.example](../.env.example) para `.env` se ainda não existir. Execute `docker compose up -d` após editar. Um novo build é necessário depois de alterar o código ou o modelo.

## Ajustar à bancada

1. Fixe a câmera sobre uma superfície fosca de cor contrastante. Deixe todas as caixas dentro do quadro, em uma camada, separadas por espaços visíveis.
2. Separe fotos da própria operação com contagem manual conhecida. Inclua a bancada vazia, uma caixa, várias caixas, luz fraca, sobreposição e embalagens de tamanhos diferentes.
3. Mantenha `WEBHOOK_URL` em branco durante a avaliação. Use outra instalação de teste se precisar preservar o histórico operacional. Compare cada marcação e registre erros por condição. Um total correto pode esconder uma caixa ausente e uma marcação falsa.
4. Aumentar `CONFIDENCE` descarta detecções de pontuação menor. Reduzir o valor pode recuperar caixas omitidas e também aumentar falsos positivos. Mude uma variável por vez. Compare com fotos diferentes das usadas no ajuste.
5. Revise a contagem visualmente antes de efetivar a entrada no estoque. A aprovação do CountCheck significa igualdade de totais. A aplicação não dá baixa em um ERP.

## Integrações

- **Webcam** usa permissão do navegador no computador do operador. Use localhost. Um acesso remoto requer HTTPS e proteção de acesso.
- **RTSP** usa a URL privada configurada no servidor. Defina `RTSP_URL` com o endereço autorizado que o contêiner consegue acessar. O painel busca um JPEG por requisição e envia o quadro à API de contagem. A cadência depende da abertura do stream e do intervalo entre quadros-chave. O leitor libera a conexão ao fim de cada captura. Um segundo leitor pode receber HTTP 409 enquanto a câmera está ocupada.
- **Webhook** recebe JSON via POST. Deixe `WEBHOOK_URL` vazia para usar o receptor local de teste. Para entrega externa, configure a URL de um serviço que aceite o [contrato da API](../README.md#api-e-webhook). Se o serviço exigir outro formato ou um token em cabeçalho, use um adaptador autorizado. O painel mostra a resposta HTTP, sem afirmar que uma mensagem foi lida pelo destinatário.
- **Repetições** usam o último resultado estável da sessão. Por exemplo, 8, 8, 8, 8, 9, 9, 9 produz eventos de 8 e 9. Uma falha de entrega é registrada e não é repetida automaticamente. Confira o identificador do evento e o receptor antes de refazer uma conferência. Uma sessão nova pode enviar outro evento para o mesmo pedido.

## Persistência e recuperação

O volume `receiving` contém `/data/countcheck.sqlite`. Pedidos, resultados enviados, tentativas de entrega e estado de leitura ficam no SQLite. A aplicação não arquiva as fotos. **Histórico** mostra os 100 eventos mais recentes.

Para gerar uma cópia consistente do banco ativo, execute na raiz. Guarde a cópia com acesso restrito. Ela contém informações comerciais.

```sh
docker compose exec -T api python -c "import sqlite3; a=sqlite3.connect('/data/countcheck.sqlite'); b=sqlite3.connect('/tmp/receiving.sqlite'); a.backup(b); b.close(); a.close()"
docker compose cp api:/tmp/receiving.sqlite "./receiving-$(date +%Y%m%d-%H%M%S).sqlite"
```

Use `docker compose down` para parar e `docker compose up -d` para iniciar de novo. A opção `-v` remove os volumes e os dados. Para restaurar, teste a cópia em uma instalação isolada antes de substituir qualquer banco. Se for expor a mais usuários, adicione autenticação e autorização, TLS, limites de acesso e uma política de retenção adequada ao ambiente.

## Diagnóstico

| Sintoma | Verificação |
| --- | --- |
| Painel sem API | Execute `docker compose ps` e `docker compose logs --tail=60 api web`. Confira se a porta publicada corresponde a `PORT`. |
| HTTP 422 | Valide o [pedido de exemplo](readme/4081.json), as quantidades inteiras e o arquivo de imagem. Use uma foto estática. |
| Foto recusada com HTTP 413 | Exporte até 8 MiB e 20 megapixels. |
| RTSP sem sinal | Confira rota de rede a partir do contêiner, credenciais e disponibilidade da câmera. Evite compartilhar logs que revelem o endereço. |
| Webhook mostra “Local” | Confirme a configuração do destino e recrie a API com `docker compose up -d`. |
| Leituras oscilam | Fixe a câmera e confira iluminação e distância. O vídeo exige três contagens iguais consecutivas. |

## Isolar o lote e revisar o resultado

Se houver vários pedidos na mesma foto, clique em **Recortar foto** na área **Visão da bancada** antes de enviar. Para iniciar um novo lote, clique antes em **Encerrar**. Selecione o pedido e arraste sobre a foto, deixando uma margem em volta de todas as caixas. Também é possível ajustar as margens por teclado. A API só recebe a área definida quando você escolhe **Contar nesta área**. Fechar o diálogo cancela a leitura. O recorte vale para aquela foto.

O fluxo comum do painel reduz JPEGs de até 32 MiB que excedem 8 MiB ou 20 megapixels. A cópia enviada tem até 2.560 pixels no lado maior. O original no dispositivo é preservado. O envio direto à API e o teste por CSV mantêm os limites de 8 MiB e 20 megapixels. Fotos grandes podem precisar de redução prévia em aparelhos com pouca memória.

Os traços amarelos indicam uma caixa a até 0,3% de uma borda (`edge`), com área menor que 2% do quadro (`small`) ou pontuação abaixo de 0,65 (`weak`). Cada detecção recebe no máximo um motivo. A pontuação do modelo não equivale a uma probabilidade calibrada de acerto.

A API informa `review_count` e `review_recommended` na resposta e no webhook. Uma leitura vazia também recomenda revisão, com zero marcações. O status `approved` indica igualdade de totais. Se houver aviso, o painel mostra **Total igual ao pedido** e **Revisar**. O envio automático continua ativo. Não use apenas esse status para lançar mercadorias no estoque. Confira volumes sem marcação e possíveis duplicações, mesmo sem alertas.

## Medir com fotos da sua doca

Separe uma pasta privada em `.local/doca/`. Fotografe lotes reais com a contagem manual conhecida e uma bancada vazia. Inclua turnos, distâncias, ângulos, iluminação e embalagens diferentes. Registre o número de caixas visíveis, sem copiar a quantidade do pedido. Guarde na mesma pasta um arquivo UTF-8 chamado `fotos.csv`. As linhas abaixo ilustram o formato.

```csv
arquivo,caixas,condicao
vazia.jpg,0,dia
frente.jpg,6,dia
lateral.jpg,4,contraluz
```

Execute na raiz com Python 3.11. O relatório fica no computador, sem abrir o banco do aplicativo ou enviar webhooks.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r api/requirements.txt
CONFIDENCE=0.55 .venv/bin/python -m api.training.audit .local/doca/fotos.csv > .local/doca/resultado.json
```

Confira `exatas`, `erro_absoluto_medio` e `vies` por condição. Viés negativo indica subcontagem em média. Analise os piores casos nas leituras individuais. Para comparar limiares, altere `CONFIDENCE` no comando e salve outro JSON. Reserve fotos de outros lotes para confirmar a escolha. O CSV mede totais. Para avaliar localizações, use retângulos anotados e o [protocolo por caixa](avaliacao.md).

## Modelo e treinamento

O [detector](../api/detector.py) usa uma rede de uma classe com grade do tipo YOLO e pesos próprios [MIT](../LICENSE). A entrada RGB float32 de 0 a 1 tem formato `[1,3,S,S]`. A saída `[1,5,S/16,S/16]` prevê presença, deslocamentos de centro e logaritmos das dimensões relativas a 80 pixels. Os pesos foram exportados para ONNX com dimensões espaciais dinâmicas.

A leitura inicial usa 288 pixels. Uma segunda vista espelhada usa 320. Quando a primeira grade contém ao menos seis propostas com pontuação a partir de 0,45 e área mediana abaixo de 3%, o detector usa 448 e 576 pixels. Ele combina previsões com IoU a partir de 0,36 e dá um voto de confiança por vista. Em cenas vazias ou com uma única marcação de pontuação inferior a 0,75, também tenta enquadrar uma caixa próxima com preenchimento ao redor da imagem.

Para treinar um candidato, baixe os ZIPs na estrutura da [avaliação](avaliacao.md#reproduzir-a-medição). Comece com uma pasta de cache vazia para evitar misturar versões de dados.

```sh
.venv/bin/python -m pip install -r api/training/requirements.txt
.venv/bin/python -m api.training.photos .local/field
.venv/bin/python -m api.training.field .local/field --output .local/field/candidato.onnx
```

O treino usa MPS quando disponível ou CPU e exporta um arquivo a cada 500 passos. A configuração padrão termina em `candidato-6500.onnx`. As plataformas podem produzir resultados numéricos diferentes. Para medir o candidato, em uma cópia isolada do projeto coloque-o em `api/models/cartons.onnx` e rode a validação. Use o teste somente após fixar todos os ajustes. Rode os [testes do sistema](../AGENTS.md#desenvolvimento-e-verificação) e reconstrua a API após a troca. O script `train.py` contém o gerador procedural e o treino histórico da rede fixa, incompatível com o decodificador atual.
