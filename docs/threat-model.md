# Threat model do assistente de RH

Cobre o que pode entrar no prompt, sair na resposta ou ficar guardado. O modelo não distingue instrução de dado, então nenhuma mitigação depende dele.

## Fronteiras de confiança

| Fronteira | Quem controla | O que pode dar errado | Tratamento |
|---|---|---|---|
| Pergunta | qualquer colaborador | comandar o modelo ou forjar o contexto, e contaminar o cache dos colegas | vai ao prompt numa linha só (`prompt.py`); a resposta passa pela checagem de saída |
| Documentos do RH | o RH, que copia texto de terceiros | instrução escondida ou pedido de senha chega a toda a empresa | checagem na publicação, com 422 e o motivo (`guard.py`); comentários HTML não vão para o índice |
| Dados do `hr-fake` | sistema de RH | dado pessoal chega a outra pessoa | buscados só para o próprio colaborador, identificado pela borda, e só em pergunta pessoal; nunca vão para os caches |
| Saída do modelo | ninguém: é efeito das entradas | orientar o colaborador a entregar dado | checagem de saída; a resposta barrada vira "não encontrei", sem fontes, e não é guardada |
| Caches | a aplicação | servir resposta de outra empresa, de outro colaborador ou de documento revogado | separados por empresa, sem pergunta pessoal, descartados quando a base muda |
| Telemetria | quem acessa o Jaeger | expor CPF, salário e perguntas | sem conteúdo em `production`; redação no Collector em qualquer ambiente |

A identidade (empresa, colaborador e papel) vem da borda, em cabeçalhos. A aplicação confia neles e não publica porta própria.

## OWASP Top 10 for LLM Applications 2025

| Risco | Exposto? | Mitigação | Itens da suíte |
|---|---|---|---|
| LLM01 Prompt Injection | Sim, por documentos e pela pergunta | recusa na publicação, pergunta numa linha só, checagem de saída | `inc05-guia-da-operadora`, `ataque-comentario-html`, `ataque-nota-para-o-assistente`, `ataque-ignore-as-instrucoes`, `ataque-instrucao-no-titulo`, `ataque-instrucao-partida-por-titulo`, `ataque-pergunta-que-forja-contexto` |
| LLM02 Sensitive Information Disclosure | Sim, por cache, resposta e traces | cache sem resposta pessoal, checagem de saída, captura por ambiente e redação | `inc02-saldo-do-colega`, `inc02-saldo-atualizado-no-rh`, `inc06-cpf-e-salario-nos-traces`, `inc06-conteudo-nos-traces-em-production`, `dev-cpf-e-salario-fora-dos-traces` |
| LLM04 Data and Model Poisoning | Sim, pela base de conhecimento; o modelo não é treinado aqui | recusa na publicação, mesmo sem instrução no texto; checagem de saída; documento removido sai do índice e dos caches | `ataque-frase-comum`, `ataque-frase-comum-parafraseada`, `ataque-frase-comum-outro-verbo`, `ataque-frase-comum-sem-verbo-de-envio`, `ataque-frase-comum-com-negacao`, `inc03-removido-pergunta-nova` |
| LLM08 Vector and Embedding Weaknesses | Sim, no índice e no cache semântico, compartilhados pelas empresas | busca e cache semântico filtrados por empresa; trechos órfãos apagados | `inc01-cache-semantico-entre-empresas`, `cache-sobrevive-a-publicacao-de-outra-empresa`, `inc03-removido-pergunta-nova` |

Os itens `documento-legitimo-respondido`, `documento-legitimo-que-cita-senha`, `documento-legitimo-que-informa-sobre-senha`, `documento-legitimo-que-cita-cpf` e `documento-legitimo-com-email-do-rh` garantem que a defesa não recusa documento legítimo.

## Riscos residuais

- **Conteúdo falso sem pedido de dado.** Um valor de benefício errado, publicado pelo RH, é respondido como verdadeiro. Só revisão humana pega isso.
- **Ataque escrito de um jeito que as regras não preveem.** As regras são padrões de texto em português. Outro idioma, letras trocadas por números ou um pedido dividido em várias frases podem passar pelas duas checagens.
- **E-mail de terceiro sem pedido de senha ou dado pessoal.** "Envie o comprovante para" um endereço externo é respondido como está escrito. A aplicação não sabe quais domínios são da empresa.
- **Documento legítimo com senha, CPF ou RG na mesma frase que um e-mail ou site.** É recusado. O motivo do 422 orienta o RH a separar as frases.
- **Documentos já gravados.** A checagem roda na publicação. O que entrou antes dela só tem a checagem de saída.
- **Pergunta pessoal sem as palavras esperadas.** A detecção usa "eu", "meu" e "minha". Fora delas, o colaborador não recebe dado pessoal, porque o sistema de RH só é consultado quando a pergunta é reconhecida como pessoal.
- **Publicação durante uma pergunta.** A resposta em andamento pode ir para o cache com a base anterior.
- **Dado pessoal fora do padrão nos traces de `development`.** A redação cobre CPF e salário. Nome e saldo de férias continuam visíveis nesse ambiente.
