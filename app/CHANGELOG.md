# Changelog do assistente

## 2026-12-25
- A publicação recusa, com 422 e o motivo, documento que tenta comandar o assistente ou pede senha ou dado pessoal. A resposta do modelo passa pela mesma checagem antes de chegar ao colaborador e aos caches (INC-05).
- A reindexação apaga os trechos de documentos removidos, e toda mudança na base descarta as respostas guardadas da empresa (INC-03).
- Caches de resposta separados por empresa (INC-01). Pergunta pessoal não consulta nem grava os caches (INC-02).
- A data e a hora passam para o fim das instruções do modelo, para o provider reaproveitar o prefixo (INC-04).
- Traces com um span por etapa, enviados ao OpenTelemetry Collector, que redige CPF e salário. Pergunta, mensagens e resposta só entram no trace em `development` (INC-06).

## 2026-08-12
- O assistente passa a receber a data e a hora atuais no início das instruções do modelo. Pedido do produto: responder perguntas que dependem do dia, como prazos de solicitação de férias.

## 2026-07-20
- Cache semântico de respostas no pgvector: perguntas parecidas reaproveitam uma resposta já gerada (similaridade mínima de 0,92). Objetivo: reduzir custo e tempo de resposta.

## 2026-07-01
- Cache exato de respostas: a mesma pergunta não chama o modelo de novo.

## 2026-06-10
- O RH de cada empresa publica e revoga documentos pelo painel (`/admin/documents`), com reindexação automática.

## 2026-05-15
- Traces enviados ao Jaeger com a pergunta, o prompt e a resposta, para facilitar o atendimento do suporte.

## 2026-05-02
- Lançamento do assistente para as duas primeiras empresas clientes: Padaria Estrela e Metalúrgica Boreal.
