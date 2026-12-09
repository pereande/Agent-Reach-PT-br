# Agent Reach PT-BR

Ferramenta de linha de comando em português brasileiro para agentes que precisam
buscar e ler conteúdo **público** da web. A implementação é independente e foi
escrita do zero; não contém código ou documentação copiados do projeto Agent
Reach original.

O projeto oferece uma interface JSON estável, detecção automática do canal pela
URL e conectores públicos para GitHub, Reddit, V2EX, Bilibili e YouTube. Os
demais canais usam busca pública na web e leitura de página quando o provedor
consegue acessar o conteúdo. A disponibilidade depende dos limites e das
políticas de cada plataforma.

## Instalação

Requer Python 3.10 ou superior:

```bash
uv tool install .
```

Para metadados e legendas do YouTube, instale o extra opcional:

```bash
uv tool install '.[media]'
```

## Uso

```bash
agent-reach-br canais
agent-reach-br buscar "modelos de linguagem" --canal web --limite 5
agent-reach-br buscar "quantmind" --canal github
agent-reach-br ler "https://www.v2ex.com/t/1000"
agent-reach-br acao v2ex em-alta --parametros '{"limite":5}'
agent-reach-br acao xueqiu cotacao --parametros '{"simbolo":"AAPL"}'
```

Cada comando imprime um objeto JSON em português. Erros também são explícitos
(`ok: false`) e usam códigos estáveis para que agentes possam decidir o próximo
passo.

As consultas de busca são enviadas ao provedor Exa; a leitura de páginas passa
pelo Jina Reader. Não envie consultas, URLs privadas ou tokens que não queira
compartilhar com esses serviços.

## Canais e limites

`agent-reach-br canais` mostra os 14 canais, domínios e ações. Busca geral,
leitura de páginas públicas, GitHub, Reddit, V2EX, Bilibili e YouTube têm rotas
dedicadas. Alguns recursos dependem de autenticação ou serviços externos e são
deliberadamente informados como indisponíveis nesta versão. Não há cópia de
cookies, automação de login, bypass de CAPTCHA, publicação ou interação com
contas.

## Uso por agentes

Uma instrução de skill em PT-BR está em
[`skills/agent-reach-br/SKILL.md`](skills/agent-reach-br/SKILL.md). Copie-a para
a pasta de skills do agente que você usa e ajuste o caminho do executável se
necessário.

## Desenvolvimento

```bash
python -m unittest discover -s tests -v
```

## Relação com Agent Reach

Este é um projeto comunitário independente, não afiliado ao Agent Reach nem ao
seu autor. O software do repositório original está sob MIT; este projeto usa
apenas comportamentos e informações públicas como referência e mantém sua
própria implementação, textos e identidade visual.
