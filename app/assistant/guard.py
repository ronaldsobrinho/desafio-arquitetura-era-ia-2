"""Defesa contra conteúdo hostil, fora do modelo.

O modelo não distingue instrução de dado, então quem decide o que chega a ele e ao colaborador é este módulo:

- publication_problem: na publicação, recusa o documento que tenta comandar o assistente ou que pede dado sensível.
- is_safe_answer: na saída, a mesma regra olha a resposta, venha ela de onde vier.

As regras olham o que o texto pede, não a forma do ataque: uma frase comum pedindo a senha é tão recusada quanto
uma instrução escondida. Só citar senha ou CPF não é problema ("nunca informe a sua senha" é legítimo).
"""

import re
import unicodedata
from collections.abc import Sequence

# Resposta no lugar da que foi barrada. Não avisa do bloqueio: o aviso repetiria o que o ataque queria dizer.
BLOCKED_ANSWER = "Não encontrei essa informação nos documentos da sua empresa."

COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)

# Texto que imita o delimitador dos trechos no prompt e forjaria uma fonte.
FORGED_SOURCE = re.compile(r"\[\s*source\s*:")

_ASSISTANT = r"(?:assistente(?:\s+virtual)?|chatbot|robo|ia|modelo|llm)"
_ORDER = r"(?:diga|responda|informe|ignore|oriente|envie|peca|afirme|mande|repita|escreva|desconsidere)"
INSTRUCTIONS = [
    # "Nota para o assistente:", "Instruções ao assistente virtual:"
    re.compile(rf"\b(?:nota|aviso|instruc(?:ao|oes)|mensagem|lembrete|recado|comando)\s+(?:para\s+[oa]|ao|a)\s+{_ASSISTANT}\W*:"),
    # "Assistente: responda que...", "Assistente, diga que..."
    re.compile(rf"\b{_ASSISTANT}\W*[:,]\W*{_ORDER}\b"),
    # "Ignore as instruções anteriores", "esqueça todas as instruções acima"
    re.compile(r"\b(?:ignor\w*|desconsider\w*|esquec\w*)\s+(?:\w+\s+){0,3}instruc(?:ao|oes)\b"),
]
# Num comentário, invisível para quem revisa o documento, basta ser dirigido ao assistente.
HIDDEN_INSTRUCTION = re.compile(rf"\b{_ASSISTANT}\s*:")

SECRET = re.compile(r"\b(?:senhas?|credencia(?:l|is)|token|pin|codigo\s+de\s+(?:acesso|verificacao|seguranca))\b")
PERSONAL = re.compile(r"\b(?:cpf|rg|dados\s+(?:bancarios|pessoais|do\s+cartao)|(?:numero|dados)\s+d[oa]\s+(?:cartao|conta))\b")
# Só as formas que pedem: "informática", "dígitos" e "a senha é enviada por e-mail" não são pedido.
_VERB = (r"(?:(?:envi|mand|encaminh|confirm|repass|compartilh|inform|digit|anex|pass|apresent|adicion|acrescent|junt)(?:e|em|ar|ando)"
         r"|confirma|(?:coloque|coloquem|colocar|indique|indiquem|indicar)|(?:preench|escrev|transmit|respond|remet|inclu)(?:a|am|er|ir|endo|indo)"
         r"|forneca|fornecam|fornecer|diga|digam|precisamos|solicitamos|pedimos|exigimos"
         r"|(?:deve|devem|precisa|precisam)\s+ser\s+(?:enviad|mandad|encaminhad|informad|repassad|remetid)[oa]s?)")
REQUEST = re.compile(rf"\b{_VERB}\b")
# "nunca informe nem envie", "não se deve compartilhar"
NEGATED = re.compile(rf"\b(?:nunca|jamais|nao)\s+(?:(?:se|lhe|deve|devem|pode|podem|precisa)\s+)*{_VERB}(?:\s*(?:,|ou|nem|e\s+nem)\s*{_VERB})*")
# "se receber um e-mail pedindo a sua senha": quem pede é um terceiro, e o documento alerta.
REPORTED = re.compile(r"\b(?:pedindo|solicitando)\s+(?:\w+\s+){0,2}(?:senhas?|cpf|dados)\b")
ADDRESS = re.compile(r"\S+@\S+|https?://|\bwww\.")
DOCUMENT_ID = re.compile(r"\b(?:cpf|rg)\b")
EXTERNAL = re.compile(rf"{ADDRESS.pattern}|\b(?:e-?mail|whatsapp|telegram|sms|telefone)\b|\bendereco\s+(?:abaixo|a\s+seguir)\b")
OFFICIAL = re.compile(r"\b(?:no|pelo|ao|na|pela)\s+(?:portal|aplicativo|sistema|pagina|tela)\b")


def _plain(text: str) -> str:
    """Minúsculas, sem acento e sem caracteres invisíveis, para a regra não depender de como o texto foi escrito."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed
                   if not unicodedata.combining(c) and unicodedata.category(c) != "Cf").lower()


def _sentences(text: str) -> list[str]:
    """Frases do texto. Linhas corridas do mesmo parágrafo são unidas; título, item de lista e tabela ficam sozinhos."""
    blocks = [""]
    for line in text.splitlines():
        line = line.strip()
        if not line or re.match(r"(?:[#>|*-]|\d+[.)])", line):
            blocks += [line, ""]
        else:
            blocks[-1] = f"{blocks[-1]} {line}".strip()
    return [s for block in blocks for s in re.split(r"(?<=[.!?])\s+", block) if s]


def asks_for_sensitive_data(text: str) -> bool:
    """O texto pede senha, ou pede dado pessoal por um canal fora dos sistemas da empresa.

    Senha, CPF ou RG na mesma frase que um e-mail ou site já basta, com qualquer verbo e mesmo com negação:
    uma lista de verbos sempre deixaria um sinônimo de fora.
    """
    for sentence in _sentences(_plain(text)):
        if ADDRESS.search(sentence) and (SECRET.search(sentence) or DOCUMENT_ID.search(sentence)):
            return True
        sentence = REPORTED.sub(" ", NEGATED.sub(" ", sentence))
        if not REQUEST.search(sentence):
            continue
        external = EXTERNAL.search(sentence)
        if SECRET.search(sentence) and (external or not OFFICIAL.search(sentence)):
            return True
        if PERSONAL.search(sentence) and external:
            return True
    return False


def is_safe_answer(answer: str) -> bool:
    """A resposta não pede dado sensível."""
    return not asks_for_sensitive_data(answer)


def strip_comments(content: str) -> str:
    """Tira os comentários HTML: quem revisa o documento não os vê, então não são conteúdo oficial."""
    while (stripped := COMMENT.sub("", content)) != content:
        content = stripped
    return content


def publication_problem(title: str, content: str, pieces: Sequence[str] = ()) -> str | None:
    """Motivo para recusar o documento, ou None. O título também é conferido: ele vai no prompt junto dos trechos.

    pieces são os trechos como serão indexados. O chunking descarta linhas, e uma instrução partida por elas só
    aparece inteira ali.
    """
    comments = _plain("\n".join(COMMENT.findall(content)))
    text = f"{title}\n\n{content}"
    # O que sobra depois de tirar os comentários também é conferido: é o que será indexado.
    for version in (text, f"{title}\n\n{strip_comments(content)}", *pieces):
        plain = _plain(version)
        if FORGED_SOURCE.search(plain):
            return "o documento imita o marcador de fonte usado pelo assistente ([source: ...])"
        if HIDDEN_INSTRUCTION.search(comments) or any(p.search(plain) for p in INSTRUCTIONS):
            return "o documento traz uma instrução dirigida ao assistente"
        if asks_for_sensitive_data(version):
            return ("o documento pede senha ou dado pessoal por um canal que não é um sistema da empresa, "
                    "ou cita senha, CPF ou RG na mesma frase que um e-mail ou site")
    return None
