"""分词。"""

from __future__ import annotations

import unicodedata

#: 分词规则变了，索引缓存必须失效。
TOKENIZER_VERSION = "tokenizer-2"

#: 中文里几乎不携带信息的字。只用在“查询覆盖率”上，索引照常保留全部词。
STOP_CHARS = frozenset("的了吗呢是在有和与及或就都也还把被给对从向于个些这那哪什么怎样如何多少几请帮我你他它可以能要想会一下少吧啊呀们么样过得着为所")
STOP_WORDS = frozenset("the a an of to in is are and or for on at it this that how what".split())


def normalise(text: str) -> str:
    """全角转半角、统一大小写，比较与分词都走这一层。"""
    return unicodedata.normalize("NFKC", text or "").lower()


def tokenize(text: str) -> list[str]:
    # 修改处："""按空白切词，直接喂给 BM25。"""
    # return normalise(text).split()

    # """按双字切分中文，按空格切分英文。"""
    import re
    text = normalise(text)
    # 提取英文单词和数字
    words = re.findall(r'[a-zA-Z0-9]+', text)
    # 提取中文字符
    chinese_chars = re.findall(r'[\u4e00-\u9fa5]', text)
    # 中文切分为双字词（Bigram），比如“退款”->“退款”，既保证匹配率，又防止单字报错
    bigrams = [chinese_chars[i] + chinese_chars[i+1] for i in range(len(chinese_chars) - 1)]
    return words + bigrams

    


def content_tokens(text: str) -> list[str]:
    """去掉虚词之后的查询词，用来算“这个问题被文档覆盖了多少”。"""
    kept = []
    for token in tokenize(text):
        if token in STOP_WORDS:
            continue
        if all(char in STOP_CHARS for char in token):
            continue
        kept.append(token)
    return kept
