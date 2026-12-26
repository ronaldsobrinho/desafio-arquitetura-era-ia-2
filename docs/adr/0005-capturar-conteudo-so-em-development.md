# 0005. Capturar conteúdo só em development e redigir no Collector

- Status: aceita
- Data: 2026-12-25
- Nível: corporativa

## Contexto

CPF e salário apareciam no Jaeger de produção, junto da pergunta e da resposta ([INC-06](../incidents/INC-06.md)). O suporte ainda precisa ver as mensagens enviadas ao modelo para investigar um caso, e um único span por pergunta não mostrava em que etapa estava o problema.

## Opções consideradas

1. Não gravar conteúdo em ambiente nenhum.
2. Gravar em todos e redigir dado pessoal.
3. Gravar só em `development` e redigir em todos.

## Decisão

Opção 3, com duas camadas independentes:

- **Captura, na aplicação:** `APP_ENV` decide num ponto só. Qualquer valor diferente de `development` não grava conteúdo.
- **Redação, no Collector:** CPF e salário são apagados em qualquer ambiente. A aplicação só exporta para o Collector, e só ele exporta para o Jaeger. Se a redação falhar, o lote é descartado.

A opção 1 deixa o suporte sem as mensagens. A opção 2 deixa em produção tudo o que a redação não reconhece, como a própria pergunta.

A redação fica no Collector, e não na aplicação, para valer também para outro serviço que passe a exportar por ele.

## Consequências

- Cada etapa tem um span, e a chamada ao modelo segue as GenAI semantic conventions.
- Em produção, um caso é investigado por empresa, origem, documentos recuperados e tokens, sem o texto.
- Qualquer valor a partir de R$ 1.000,00 também é apagado, para pegar salário sem rótulo.
- Nome e saldo de férias continuam visíveis em `development`.
- As regras precisam de um grupo por contexto (`span` e `spanevent`). Numa lista só, o Collector aplica todas pelo contexto de evento, e o span sem evento passa sem redação.
- Em produção não há conteúdo que denuncie uma redação quebrada. Por isso o CI também roda os itens de `development`.

## Evidência

- `otel/collector.yaml` e `CAPTURE_CONTENT` em `app/assistant/config.py`.
- Itens da suíte: `inc06-cpf-e-salario-nos-traces`, `inc06-conteudo-nos-traces-em-production`, `trace-com-span-por-etapa` e, em `development`, `dev-cpf-e-salario-fora-dos-traces`.
