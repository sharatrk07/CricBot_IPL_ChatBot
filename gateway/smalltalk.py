"""Everyday messages ("hi, how are you?") answered with set replies, without Rasa.

``split`` peels known phrases off the start of a message:
  * nothing left over      -> the whole message was small talk; reply to each part
  * a greeting, then more  -> say hello back and answer the rest ("hey, most sixes?")
Anything else is left untouched for the rest of the bot.
"""
import re
from typing import List, Tuple

# (kind, pattern over lower-case words without apostrophes, reply)
RULES = [
    ("greet", r"(?:hi+|hello+|hey+|heya|hiya|yo|namaste|good (?:morning|afternoon|evening))(?: there)?",
     "Hello!"),
    ("how", r"(?:how (?:are|r) (?:you|u)(?: doing)?(?: today)?|how(?:s| is) it going|how are things|"
            r"how have you been|how do you do|whats up|what is up|wassup|sup)",
     "I'm doing great, thanks for asking! 😊"),
    ("doing", r"(?:what (?:are|r) (?:you|u) (?:doing|upto|up to)(?: now| right now| today)?|what (?:you|u) doing)",
     "I'm ready to dig through IPL stats for you."),
    ("looking", r"(?:what (?:are |r )?(?:you|u) (?:are )?(?:looking|searching) for|what do you want|"
                r"why are you here|what are you here for)",
     "I'm here to help you find IPL stats."),
    ("name", r"(?:what(?:s| is) your name|who (?:are|r) (?:you|u)|tell me (?:your name|about yourself))",
     "I'm CricBot, your IPL stats assistant."),
    ("maker", r"(?:who (?:made|created|built|developed) (?:you|u)|who is your (?:creator|developer))",
     "I'm CricBot, built as an MCA capstone project at PES University."),
    ("bot", r"(?:are|r) (?:you|u) (?:a )?(?:bot|chatbot|robot|human|real|real person)",
     "I'm a chatbot, not a person."),
    ("can", r"(?:what can (?:you|u) do(?: for me)?|how can (?:you|u) help(?: me)?|what can (?:you|u) help(?: me)? with|"
            r"what can i ask(?: you)?|can (?:you|u) help(?: me)?|i need help|help(?: me)?)",
     "Happy to help! 🏏 You can ask me about run and wicket leaders, player records, batter against bowler, "
     "team results and IPL titles. Tap one below to see how it works."),
    ("thanks", r"(?:thank (?:you|u)(?: so much| very much)?|thanks(?: a lot| so much)?|thx|much appreciated)",
     "You're welcome!"),
    ("bye", r"(?:bye(?: bye)?|goodbye|see (?:you|u)(?: later| soon)?|take care|good night)",
     "Goodbye! Come back any time for more IPL stats."),
    ("praise", r"(?:(?:you are|youre|u r) (?:awesome|great|good|amazing|smart|cool|the best)|"
               r"good (?:bot|job)|well done|nice(?: one)?|awesome|great|cool|super)",
     "Thank you!"),
    ("complaint", r"(?:you are|youre|u r) (?:useless|bad|stupid|dumb|wrong)",
     "Sorry about that! Let me try again. Name the player, team or season you mean."),
    ("bored", r"(?:i am|im) (?:bored|getting bored)", "Let's fix that with some cricket."),
    ("sad", r"(?:i am|im) (?:sad|upset|unhappy|not well|feeling (?:bad|sad|low))",
     "Sorry to hear that. Maybe some cricket will help."),
    ("fine", r"(?:(?:i am|im) (?:good|fine|great|ok|okay|doing (?:good|well))|doing (?:good|well)|fine)",
     "Good to hear!"),
    ("ok", r"(?:ok(?:ay)?|alright|got it|hmm+)", "Sure."),
    ("offtopic", r"(?:(?:what(?:s| is)|hows|how is) (?:the )?(?:weather|news|time)(?: [a-z]+){0,4}|"
                 r"tell me a (?:joke|story)|sing (?:me )?a song|what time is it)",
     "That one's outside my pitch! 😄 I only know about the IPL. Want a cricket stat instead? Tap one below."),
]
_COMPILED = [(kind, re.compile(r"(?:%s)(?= |$)" % pattern), reply) for kind, pattern, reply in RULES]
# Words that may sit between phrases without changing anything.
_FILLER = re.compile(r"(?:and all|and|so|then|also|there|bot|cricbot|buddy|bro|dear|please|oh|well)(?= |$)")

PREFIXABLE = {"greet", "how", "thanks"}  # safe to answer and then carry on with the question
_INVITE_AFTER = {"greet", "how", "doing", "looking", "name", "bored", "sad", "fine", "praise"}


def split(message: str) -> Tuple[str, str]:
    """(small-talk reply or "", remaining question or "")."""
    words = list(re.finditer(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)?", message))
    tokens = [re.sub(r"['’]", "", w.group().lower()) for w in words]
    text = " ".join({"wt": "what", "wat": "what", "wht": "what"}.get(t, t) for t in tokens)
    kinds: List[str] = []
    replies: List[str] = []
    pos = 0
    while pos < len(text):
        matches = [(m.end(), kind, reply) for kind, pattern, reply in _COMPILED for m in [pattern.match(text, pos)] if m]
        if matches:
            end, kind, reply = max(matches)
            if kind not in kinds:
                kinds.append(kind)
                replies.append(reply)
        else:
            filler = _FILLER.match(text, pos)
            if not filler:
                break
            end = filler.end()
        pos = end + 1
    if not kinds:
        return "", message
    if pos < len(text):  # something else follows
        if not set(kinds) <= PREFIXABLE:
            return "", message
        return " ".join(replies), message[words[text[:pos].count(" ")].start():]
    if kinds[-1] in _INVITE_AFTER:
        replies.append("What would you like to know about the IPL?")
    return " ".join(replies), ""
