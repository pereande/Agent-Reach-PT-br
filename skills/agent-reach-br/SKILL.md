# Agent Reach PT-BR

Use esta ferramenta para pesquisas e leituras públicas da web quando as
ferramentas nativas do agente não forem suficientes.

## Comandos

- `agent-reach-br canais`: lista canais, ações e restrições.
- `agent-reach-br buscar "termo" --canal web --limite 5`: busca na web.
- `agent-reach-br buscar "termo" --canal github`: pesquisa repositórios.
- `agent-reach-br ler "https://..."`: lê uma página pública e detecta o canal.
- `agent-reach-br acao v2ex em-alta --parametros '{"limite":5}'`: chama uma ação
  específica; os parâmetros devem ser JSON.

As respostas são um único objeto JSON em português. A ferramenta é somente
leitura: não publica, comenta, envia mensagens nem tenta contornar barreiras de
acesso. Ações que exigem autenticação são informadas como indisponíveis.
