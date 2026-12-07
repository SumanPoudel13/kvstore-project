"""Splits a command line into words; double quotes group words or allow ""."""


def tokenize(line):
    words = []
    current = []
    in_word = False
    in_quotes = False
    position = 0
    while position < len(line):
        char = line[position]
        if in_quotes:
            if char == "\\" and position + 1 < len(line):
                position += 1
                current.append(line[position])
            elif char == '"':
                in_quotes = False
            else:
                current.append(char)
        elif char == '"':
            in_quotes = True
            in_word = True
        elif char.isspace():
            if in_word:
                words.append("".join(current))
                current, in_word = [], False
        else:
            current.append(char)
            in_word = True
        position += 1
    if in_word:
        words.append("".join(current))
    return words
