# SPDX-License-Identifier: GPL-3.0-or-later
# auku_. Portable code generator. Field 0 is target 0 nu_, 1 Python or 2 JavaScript.
# Field 1 selects an operation. Fields 2 to 7 contain validated operands.
# The host parses syntax and supplies literal encodings, names and control-flow addresses.
# Only this program chooses the emitted instructions and destination expressions.
load 0
jz forward
load 1
push "add"
text_equal
jz target0
push "("
load 2
add
push " + "
add
load 3
add
push ")"
add
print
halt
target0:
load 1
push "sub"
text_equal
jz target1
push "("
load 2
add
push " - "
add
load 3
add
push ")"
add
print
halt
target1:
load 1
push "mul"
text_equal
jz target2
push "("
load 2
add
push " * "
add
load 3
add
push ")"
add
print
halt
target2:
load 1
push "div"
text_equal
jz target3
load 0
push 1
eq
jz jstarget3
push "("
load 2
add
push " // "
add
load 3
add
push ")"
add
print
halt
jstarget3:
push "Math.floor("
load 2
add
push " / "
add
load 3
add
push ")"
add
print
halt
target3:
load 1
push "true_div"
text_equal
jz target4
push "("
load 2
add
push " / "
add
load 3
add
push ")"
add
print
halt
target4:
load 1
push "mod"
text_equal
jz target5
load 0
push 1
eq
jz jstarget5
push "("
load 2
add
push " % "
add
load 3
add
push ")"
add
print
halt
jstarget5:
push "nuMod("
load 2
add
push ", "
add
load 3
add
push ")"
add
print
halt
target5:
load 1
push "square"
text_equal
jz target6
load 0
push 1
eq
jz jstarget6
push "("
load 2
add
push " ** 2)"
add
print
halt
jstarget6:
push "("
load 2
add
push " * "
add
load 2
add
push ")"
add
print
halt
target6:
load 1
push "hypot"
text_equal
jz target7
load 0
push 1
eq
jz jstarget7
push "math.hypot("
load 2
add
push ", "
add
load 3
add
push ")"
add
print
halt
jstarget7:
push "Math.hypot("
load 2
add
push ", "
add
load 3
add
push ")"
add
print
halt
target7:
load 1
push "sum3"
text_equal
jz target8
push "("
load 2
add
push " + ("
add
load 3
add
push " + "
add
load 4
add
push "))"
add
print
halt
target8:
load 1
push "mean2"
text_equal
jz target9
push "("
load 2
add
push " / 2 + "
add
load 3
add
push " / 2)"
add
print
halt
target9:
load 1
push "abs"
text_equal
jz target10
load 0
push 1
eq
jz jstarget10
push "abs("
load 2
add
push ")"
add
print
halt
jstarget10:
push "Math.abs("
load 2
add
push ")"
add
print
halt
target10:
load 1
push "min2"
text_equal
jz target11
load 0
push 1
eq
jz jstarget11
push "min("
load 2
add
push ", "
add
load 3
add
push ")"
add
print
halt
jstarget11:
push "Math.min("
load 2
add
push ", "
add
load 3
add
push ")"
add
print
halt
target11:
load 1
push "max2"
text_equal
jz target12
load 0
push 1
eq
jz jstarget12
push "max("
load 2
add
push ", "
add
load 3
add
push ")"
add
print
halt
jstarget12:
push "Math.max("
load 2
add
push ", "
add
load 3
add
push ")"
add
print
halt
target12:
load 1
push "clamp"
text_equal
jz target13
load 0
push 1
eq
jz jstarget13
push "min(max("
load 2
add
push ", "
add
load 3
add
push "), "
add
load 4
add
push ")"
add
print
halt
jstarget13:
push "Math.min(Math.max("
load 2
add
push ", "
add
load 3
add
push "), "
add
load 4
add
push ")"
add
print
halt
target13:
load 1
push "distance2"
text_equal
jz target14
load 0
push 1
eq
jz jstarget14
push "math.hypot("
load 2
add
push " - "
add
load 4
add
push ", "
add
load 3
add
push " - "
add
load 5
add
push ")"
add
print
halt
jstarget14:
push "Math.hypot("
load 2
add
push " - "
add
load 4
add
push ", "
add
load 3
add
push " - "
add
load 5
add
push ")"
add
print
halt
target14:
load 1
push "dot2"
text_equal
jz target15
push "("
load 2
add
push " * "
add
load 4
add
push " + "
add
load 3
add
push " * "
add
load 5
add
push ")"
add
print
halt
target15:
load 1
push "distance3"
text_equal
jz target16
load 0
push 1
eq
jz jstarget16
push "math.hypot(math.hypot("
load 2
add
push " - "
add
load 5
add
push ", "
add
load 3
add
push " - "
add
load 6
add
push "), "
add
load 4
add
push " - "
add
load 7
add
push ")"
add
print
halt
jstarget16:
push "Math.hypot("
load 2
add
push " - "
add
load 5
add
push ", "
add
load 3
add
push " - "
add
load 6
add
push ", "
add
load 4
add
push " - "
add
load 7
add
push ")"
add
print
halt
target16:
load 1
push "dot3"
text_equal
jz target17
push "("
load 2
add
push " * "
add
load 5
add
push " + "
add
load 3
add
push " * "
add
load 6
add
push " + "
add
load 4
add
push " * "
add
load 7
add
push ")"
add
print
halt
target17:
load 1
push "relu"
text_equal
jz target18
load 0
push 1
eq
jz jstarget18
push "max(0, "
load 2
add
push ")"
add
print
halt
jstarget18:
push "Math.max(0, "
load 2
add
push ")"
add
print
halt
target18:
load 1
push "sigmoid"
text_equal
jz target19
push "nuSigmoid("
load 2
add
push ")"
add
print
halt
target19:
load 1
push "array_min"
text_equal
jz target20
load 0
push 1
eq
jz jstarget20
push "min("
load 2
add
push ")"
add
print
halt
jstarget20:
push "Math.min(..."
load 2
add
push ")"
add
print
halt
target20:
load 1
push "array_max"
text_equal
jz target21
load 0
push 1
eq
jz jstarget21
push "max("
load 2
add
push ")"
add
print
halt
jstarget21:
push "Math.max(..."
load 2
add
push ")"
add
print
halt
target21:
load 1
push "array_sum"
text_equal
jz target22
load 0
push 1
eq
jz jstarget22
push "sum("
load 2
add
push ")"
add
print
halt
jstarget22:
load 2
push ".reduce((a, b) => a + b, 0)"
add
print
halt
target22:
load 1
push "array_mean"
text_equal
jz target23
load 0
push 1
eq
jz jstarget23
push "(sum("
load 2
add
push ") / len("
add
load 2
add
push "))"
add
print
halt
jstarget23:
push "("
load 2
add
push ".reduce((a, b) => a + b, 0) / "
add
load 2
add
push ".length)"
add
print
halt
target23:
load 1
push "array_variance"
text_equal
jz target24
push "nuVariance("
load 2
add
push ")"
add
print
halt
target24:
load 1
push "transpose"
text_equal
jz target25
load 0
push 1
eq
jz jstarget25
push "[list(row) for row in zip(*"
load 2
add
push ")]"
add
print
halt
jstarget25:
load 2
push "[0].map((_, i) => "
add
load 2
add
push ".map(row => row[i]))"
add
print
halt
target25:
load 1
push "softmax"
text_equal
jz target26
push "nuSoftmax("
load 2
add
push ")"
add
print
halt
target26:
load 1
push "cross3"
text_equal
jz target27
push "nuCross("
load 2
add
push ", "
add
load 3
add
push ")"
add
print
halt
target27:
load 1
push "normalize3"
text_equal
jz target28
push "nuNormalize("
load 2
add
push ")"
add
print
halt
target28:
load 1
push "matmul"
text_equal
jz target29
push "nuMatMul("
load 2
add
push ", "
add
load 3
add
push ")"
add
print
halt
target29:
load 1
push "len"
text_equal
jz target30
load 0
push 1
eq
jz jstarget30
push "len("
load 2
add
push ")"
add
print
halt
jstarget30:
push "Array.from("
load 2
add
push ").length"
add
print
halt
target30:
load 1
push "index"
text_equal
jz target31
load 0
push 1
eq
jz jstarget31
load 2
push "["
add
load 3
add
push "]"
add
print
halt
jstarget31:
push "Array.from("
load 2
add
push ").at("
add
load 3
add
push ")"
add
print
halt
target31:
load 1
push "setindex"
text_equal
jz target32
load 0
push 1
eq
jz jstarget32
load 2
push "["
add
load 3
add
push "] = "
add
load 4
add
print
halt
jstarget32:
load 2
push "[("
add
load 3
add
push " + "
add
load 2
add
push ".length) % "
add
load 2
add
push ".length] = "
add
load 4
add
push "\u003b"
add
print
halt
target32:
load 1
push "list"
text_equal
jz target33
push "["
load 2
add
push "]"
add
print
halt
target33:
load 1
push "store"
text_equal
jz target34
load 0
push 1
eq
jz jstarget34
load 2
push " = "
add
load 3
add
print
halt
jstarget34:
load 2
push " = "
add
load 3
add
push "\u003b"
add
print
halt
target34:
load 1
push "declare"
text_equal
jz target35
load 0
push 1
eq
jz jstarget35
load 2
push " = "
add
load 3
add
print
halt
jstarget35:
push "let "
load 2
add
push " = "
add
load 3
add
push "\u003b"
add
print
halt
target35:
load 1
push "print"
text_equal
jz target36
load 0
push 1
eq
jz jstarget36
push "print("
load 2
add
push ")"
add
print
halt
jstarget36:
push "console.log("
load 2
add
push ")\u003b"
add
print
halt
target36:
load 1
push "if"
text_equal
jz target37
load 0
push 1
eq
jz jstarget37
push "if "
load 2
add
push ":"
add
print
halt
jstarget37:
push "if ("
load 2
add
push ") {"
add
print
halt
target37:
load 1
push "else"
text_equal
jz target38
load 0
push 1
eq
jz jstarget38
push "else:"
print
halt
jstarget38:
push "} else {"
print
halt
target38:
load 1
push "while"
text_equal
jz target39
load 0
push 1
eq
jz jstarget39
push "while "
load 2
add
push ":"
add
print
halt
jstarget39:
push "while ("
load 2
add
push ") {"
add
print
halt
target39:
load 1
push "end"
text_equal
jz target40
load 0
push 1
eq
jz jstarget40
push ""
print
halt
jstarget40:
push "}"
print
halt
target40:
load 1
push "fn"
text_equal
jz target41
load 0
push 1
eq
jz jstarget41
push "def "
load 2
add
push "("
add
load 3
add
push "):"
add
print
halt
jstarget41:
push "function "
load 2
add
push "("
add
load 3
add
push ") {"
add
print
halt
target41:
load 1
push "call"
text_equal
jz target42
load 2
push "("
add
load 3
add
push ")"
add
print
halt
target42:
load 1
push "ret"
text_equal
jz target43
load 0
push 1
eq
jz jstarget43
push "return "
load 2
add
print
halt
jstarget43:
push "return "
load 2
add
push "\u003b"
add
print
halt
target43:
load 1
push "fnend"
text_equal
jz target44
load 0
push 1
eq
jz jstarget44
push ""
print
halt
jstarget44:
push "}"
print
halt
target44:
load 1
push "preamble"
text_equal
jz target45
load 0
push 1
eq
jz jstarget45
push "# nu_ · portable stack and local call frames\ns, mem, frames = [], {}, []\npc, steps = 0, 0\nwhile True:\n    steps += 1\n    if steps > 1000000:\n        raise RuntimeError('nu_ work limit')"
print
halt
jstarget45:
push "// nu_ · portable stack and local call frames\nconst s = [], frames = []\u003b\nlet mem = {}, pc = 0, steps = 0\u003b\nwhile (true) {\n    if (++steps > 1000000) throw Error('nu_ work limit')\u003b"
print
halt
target45:
load 1
push "block"
text_equal
jz target46
load 0
push 1
eq
jz jstarget46
push "if pc == "
load 2
add
push ":"
add
print
halt
jstarget46:
push "if (pc === "
load 2
add
push ") {"
add
print
halt
target46:
load 1
push "branch"
text_equal
jz target47
load 0
push 1
eq
jz jstarget47
push "pc = "
load 2
add
push "\ncontinue"
add
print
halt
jstarget47:
push "pc = "
load 2
add
push "\u003b\ncontinue\u003b"
add
print
halt
target47:
load 1
push "jz"
text_equal
jz target48
load 0
push 1
eq
jz jstarget48
push "pc = "
load 2
add
push " if s.pop() else "
add
load 3
add
push "\ncontinue"
add
print
halt
jstarget48:
push "pc = nuTruth(s.pop()) ? "
load 2
add
push " : "
add
load 3
add
push "\u003b\ncontinue\u003b"
add
print
halt
target48:
load 1
push "invoke"
text_equal
jz target49
load 0
push 1
eq
jz jstarget49
push "if len(frames) >= 32:\n    raise RuntimeError('nu_ call limit')\nframes.append(("
load 2
add
push ", mem))\nmem, pc = {}, "
add
load 3
add
push "\ncontinue"
add
print
halt
jstarget49:
push "if (frames.length >= 32) throw Error('nu_ call limit')\u003b\nframes.push(["
load 2
add
push ", mem])\u003b\nmem = {}\u003b\npc = "
add
load 3
add
push "\u003b\ncontinue\u003b"
add
print
halt
target49:
load 1
push "return"
text_equal
jz target50
load 0
push 1
eq
jz jstarget50
push "pc, mem = frames.pop()\ncontinue"
print
halt
jstarget50:
push "[pc, mem] = frames.pop()\u003b\ncontinue\u003b"
print
halt
target50:
load 1
push "halt"
text_equal
jz target51
load 0
push 1
eq
jz jstarget51
push "break"
print
halt
jstarget51:
push "break\u003b"
print
halt
target51:
load 1
push "push"
text_equal
jz target52
load 0
push 1
eq
jz jstarget52
push "s.append("
load 2
add
push ")"
add
print
halt
jstarget52:
push "s.push("
load 2
add
push ")\u003b"
add
print
halt
target52:
load 1
push "assign"
text_equal
jz target53
load 0
push 1
eq
jz jstarget53
push "mem["
load 2
add
push "] = s.pop()"
add
print
halt
jstarget53:
push "mem["
load 2
add
push "] = s.pop()\u003b"
add
print
halt
target53:
load 1
push "drop"
text_equal
jz target54
load 0
push 1
eq
jz jstarget54
push "s.pop()"
print
halt
jstarget54:
push "s.pop()\u003b"
print
halt
target54:
load 1
push "pop"
text_equal
jz target55
load 0
push 1
eq
jz jstarget55
load 2
push " = s.pop()"
add
print
halt
jstarget55:
push "const "
load 2
add
push " = s.pop()\u003b"
add
print
halt
target55:
load 1
push "take"
text_equal
jz target56
load 0
push 1
eq
jz jstarget56
push "a = s[-"
load 2
add
push ":]\ndel s[-"
add
load 2
add
push ":]\ns.append(a)"
add
print
halt
jstarget56:
push "s.push(s.splice(s.length - "
load 2
add
push ", "
add
load 2
add
push "))\u003b"
add
print
halt
target56:
load 1
push "postamble"
text_equal
jz target57
load 0
push 1
eq
jz jstarget57
push "    raise RuntimeError('Invalid nu_ jump')"
print
halt
jstarget57:
push "    throw Error('Invalid nu_ jump')\u003b\n}"
print
halt
target57:
load 1
push "sin"
text_equal
jz target58
load 0
push 1
eq
jz jstarget58
push "math.sin("
load 2
add
push ")"
add
print
halt
jstarget58:
push "Math.sin("
load 2
add
push ")"
add
print
halt
target58:
load 1
push "cos"
text_equal
jz target59
load 0
push 1
eq
jz jstarget59
push "math.cos("
load 2
add
push ")"
add
print
halt
jstarget59:
push "Math.cos("
load 2
add
push ")"
add
print
halt
target59:
load 1
push "sqrt"
text_equal
jz target60
load 0
push 1
eq
jz jstarget60
push "math.sqrt("
load 2
add
push ")"
add
print
halt
jstarget60:
push "Math.sqrt("
load 2
add
push ")"
add
print
halt
target60:
load 1
push "eq"
text_equal
jz target61
load 0
push 1
eq
jz jstarget61
push "int("
load 2
add
push " == "
add
load 3
add
push ")"
add
print
halt
jstarget61:
push "Number("
load 2
add
push " === "
add
load 3
add
push ")"
add
print
halt
target61:
load 1
push "ne"
text_equal
jz target62
load 0
push 1
eq
jz jstarget62
push "int("
load 2
add
push " != "
add
load 3
add
push ")"
add
print
halt
jstarget62:
push "Number("
load 2
add
push " !== "
add
load 3
add
push ")"
add
print
halt
target62:
load 1
push "gt"
text_equal
jz target63
load 0
push 1
eq
jz jstarget63
push "int("
load 2
add
push " > "
add
load 3
add
push ")"
add
print
halt
jstarget63:
push "Number("
load 2
add
push " > "
add
load 3
add
push ")"
add
print
halt
target63:
load 1
push "ge"
text_equal
jz target64
load 0
push 1
eq
jz jstarget64
push "int("
load 2
add
push " >= "
add
load 3
add
push ")"
add
print
halt
jstarget64:
push "Number("
load 2
add
push " >= "
add
load 3
add
push ")"
add
print
halt
target64:
load 1
push "lt"
text_equal
jz target65
load 0
push 1
eq
jz jstarget65
push "int("
load 2
add
push " < "
add
load 3
add
push ")"
add
print
halt
jstarget65:
push "Number("
load 2
add
push " < "
add
load 3
add
push ")"
add
print
halt
target65:
load 1
push "le"
text_equal
jz target66
load 0
push 1
eq
jz jstarget66
push "int("
load 2
add
push " <= "
add
load 3
add
push ")"
add
print
halt
jstarget66:
push "Number("
load 2
add
push " <= "
add
load 3
add
push ")"
add
print
halt
target66:
load 1
push "text_equal"
text_equal
jz target67
load 0
push 1
eq
jz jstarget67
push "int("
load 2
add
push " == "
add
load 3
add
push ")"
add
print
halt
jstarget67:
push "Number("
load 2
add
push " === "
add
load 3
add
push ")"
add
print
halt
target67:
load 1
push "nuMod"
text_equal
jz target68
load 0
push 1
eq
jz jstarget68
push ""
print
halt
jstarget68:
push "function nuMod(a, b) {\n    let r = a % b\u003b\n    return r !== 0 && (r < 0) !== (b < 0) ? r + b : r\u003b\n}"
print
halt
target68:
load 1
push "nuTruth"
text_equal
jz target69
load 0
push 1
eq
jz jstarget69
push ""
print
halt
jstarget69:
push "function nuTruth(x) {\n    return Array.isArray(x) ? x.length > 0 : Boolean(x)\u003b\n}"
print
halt
target69:
load 1
push "nuSigmoid"
text_equal
jz target70
load 0
push 1
eq
jz jstarget70
push "def nuSigmoid(x):\n    t = math.exp(-abs(x))\n    return 1 / (1 + t) if x >= 0 else t / (1 + t)"
print
halt
jstarget70:
push "function nuSigmoid(x) {\n    const t = Math.exp(-Math.abs(x))\u003b\n    return x >= 0 ? 1 / (1 + t) : t / (1 + t)\u003b\n}"
print
halt
target70:
load 1
push "nuVariance"
text_equal
jz target71
load 0
push 1
eq
jz jstarget71
push "def nuVariance(a):\n    mean = sum(a) / len(a)\n    return sum((x - mean) ** 2 for x in a) / len(a)"
print
halt
jstarget71:
push "function nuVariance(a) {\n    const mean = a.reduce((x, y) => x + y, 0) / a.length\u003b\n    return a.reduce((n, x) => n + (x - mean) ** 2, 0) / a.length\u003b\n}"
print
halt
target71:
load 1
push "nuSoftmax"
text_equal
jz target72
load 0
push 1
eq
jz jstarget72
push "def nuSoftmax(a):\n    m = max(a)\n    weights = [math.exp(x - m) for x in a]\n    total = sum(weights)\n    return [x / total for x in weights]"
print
halt
jstarget72:
push "function nuSoftmax(a) {\n    const high = Math.max(...a)\u003b\n    const weights = a.map(x => Math.exp(x - high))\u003b\n    const total = weights.reduce((x, y) => x + y, 0)\u003b\n    return weights.map(x => x / total)\u003b\n}"
print
halt
target72:
load 1
push "nuMatMul"
text_equal
jz target73
load 0
push 1
eq
jz jstarget73
push "def nuMatMul(a, b):\n    return [[sum(x * y for x, y in zip(row, col)) for col in zip(*b)] for row in a]"
print
halt
jstarget73:
push "function nuMatMul(a, b) {\n    return a.map(row => b[0].map((_, j) =>\n        row.reduce((sum, x, k) => sum + x * b[k][j], 0)))\u003b\n}"
print
halt
target73:
load 1
push "nuCross"
text_equal
jz target74
load 0
push 1
eq
jz jstarget74
push "def nuCross(a, b):\n    return [a[i-2] * b[i-1] - a[i-1] * b[i-2] for i in range(3)]"
print
halt
jstarget74:
push "function nuCross(a, b) {\n    return a.map((_, i) => a[(i+1)%3] * b[(i+2)%3] - a[(i+2)%3] * b[(i+1)%3])\u003b\n}"
print
halt
target74:
load 1
push "nuNormalize"
text_equal
jz target75
load 0
push 1
eq
jz jstarget75
push "def nuNormalize(a):\n    high = max(abs(x) for x in a)\n    v = [x / high for x in a]\n    norm = math.sqrt(sum(x * x for x in v))\n    return [x / norm for x in v]"
print
halt
jstarget75:
push "function nuNormalize(a) {\n    const high = Math.max(...a.map(Math.abs))\u003b\n    const v = a.map(x => x / high)\u003b\n    const norm = Math.hypot(...v)\u003b\n    return v.map(x => x / norm)\u003b\n}"
print
halt
target75:
push "unsupported"
print
halt
forward:
load 1
push "literal"
text_equal
jz emit0
push "push "
load 2
add
print
halt
emit0:
load 1
push "variable"
text_equal
jz emit1
push "load "
load 2
add
print
halt
emit1:
load 1
push "assign"
text_equal
jz emit2
push "store "
load 2
add
print
halt
emit2:
load 1
push "list"
text_equal
jz emit3
push "array "
load 2
add
print
halt
emit3:
load 1
push "element"
text_equal
jz emit4
push "index"
print
halt
emit4:
load 1
push "update"
text_equal
jz emit5
push "setindex"
print
halt
emit5:
load 1
push "output"
text_equal
jz emit6
push "print"
print
halt
emit6:
load 1
push "discard"
text_equal
jz emit7
push "pop"
print
halt
emit7:
load 1
push "+"
text_equal
jz emit8
push "add"
print
halt
emit8:
load 1
push "-"
text_equal
jz emit9
push "sub"
print
halt
emit9:
load 1
push "*"
text_equal
jz emit10
push "mul"
print
halt
emit10:
load 1
push "/"
text_equal
jz emit11
push "true_div"
print
halt
emit11:
load 1
push "//"
text_equal
jz emit12
push "div"
print
halt
emit12:
load 1
push "%"
text_equal
jz emit13
push "mod"
print
halt
emit13:
load 1
push "<"
text_equal
jz emit14
push "lt"
print
halt
emit14:
load 1
push ">"
text_equal
jz emit15
push "gt"
print
halt
emit15:
load 1
push "<="
text_equal
jz emit16
push "le"
print
halt
emit16:
load 1
push ">="
text_equal
jz emit17
push "ge"
print
halt
emit17:
load 1
push "=="
text_equal
jz emit18
push "eq"
print
halt
emit18:
load 1
push "!="
text_equal
jz emit19
push "ne"
print
halt
emit19:
load 1
push "==="
text_equal
jz emit20
push "eq"
print
halt
emit20:
load 1
push "!=="
text_equal
jz emit21
push "ne"
print
halt
emit21:
load 1
push "same"
text_equal
jz emit22
push "text_equal"
print
halt
emit22:
load 1
push "different"
text_equal
jz emit23
push "text_equal\npush 0\neq"
print
halt
emit23:
load 1
push "negative"
text_equal
jz emit24
push "push -1\nmul"
print
halt
emit24:
load 1
push "boolNot"
text_equal
jz emit25
push "push 0\neq"
print
halt
emit25:
load 1
push "pow2"
text_equal
jz emit26
push "square"
print
halt
emit26:
load 1
push "size"
text_equal
jz emit27
push "len"
print
halt
emit27:
load 1
push "sqrt"
text_equal
jz emit28
push "sqrt"
print
halt
emit28:
load 1
push "sin"
text_equal
jz emit29
push "sin"
print
halt
emit29:
load 1
push "cos"
text_equal
jz emit30
push "cos"
print
halt
emit30:
load 1
push "abs"
text_equal
jz emit31
push "abs"
print
halt
emit31:
load 1
push "min"
text_equal
jz emit32
push "min2"
print
halt
emit32:
load 1
push "max"
text_equal
jz emit33
push "max2"
print
halt
emit33:
load 1
push "minValue"
text_equal
jz emit34
push "array_min"
print
halt
emit34:
load 1
push "maxValue"
text_equal
jz emit35
push "array_max"
print
halt
emit35:
load 1
push "sum"
text_equal
jz emit36
push "array_sum"
print
halt
emit36:
load 1
push "mean"
text_equal
jz emit37
push "array_mean"
print
halt
emit37:
load 1
push "hypot"
text_equal
jz emit38
push "hypot"
print
halt
emit38:
load 1
push "roundDown"
text_equal
jz emit39
push "push 1\ndiv"
print
halt
emit39:
load 1
push "branch"
text_equal
jz emit40
push "jz otherwise_"
load 2
add
print
halt
emit40:
load 1
push "elseBranch"
text_equal
jz emit41
push "jump done_"
load 2
add
push "\notherwise_"
add
load 2
add
push ":"
add
print
halt
emit41:
load 1
push "elseEnd"
text_equal
jz emit42
push "done_"
load 2
add
push ":"
add
print
halt
emit42:
load 1
push "endIf"
text_equal
jz emit43
push "otherwise_"
load 2
add
push ":"
add
print
halt
emit43:
load 1
push "loop"
text_equal
jz emit44
push "again_"
load 2
add
push ":"
add
print
halt
emit44:
load 1
push "check"
text_equal
jz emit45
push "jz done_"
load 2
add
print
halt
emit45:
load 1
push "repeat"
text_equal
jz emit46
push "jump again_"
load 2
add
push "\ndone_"
add
load 2
add
push ":"
add
print
halt
emit46:
load 1
push "leave"
text_equal
jz emit47
push "jump done_"
load 2
add
print
halt
emit47:
load 1
push "func"
text_equal
jz emit48
push "function_"
load 2
add
push ":"
add
print
halt
emit48:
load 1
push "invoke"
text_equal
jz emit49
push "call function_"
load 2
add
print
halt
emit49:
load 1
push "result"
text_equal
jz emit50
push "ret"
print
halt
emit50:
load 1
push "halt"
text_equal
jz emit51
push "halt"
print
halt
emit51:
load 1
push "range"
text_equal
jz emit52
push "push "
load 3
add
push "\nstore "
add
load 2
add
print
halt
emit52:
load 1
push "increment"
text_equal
jz emit53
push "load "
load 2
add
push "\npush "
add
load 3
add
push "\nadd\nstore "
add
load 2
add
print
halt
emit53:
load 1
push "condition"
text_equal
jz emit54
push "load "
load 2
add
push "\nload "
add
load 3
add
push "\n"
add
load 4
add
push "\njz done_"
add
load 5
add
print
halt
emit54:
load 1
push "jsRem"
text_equal
jz emit55
push "store "
load 3
add
push "\nstore "
add
load 2
add
push "\nload "
add
load 2
add
push "\npush 0\nlt\njz positive_"
add
load 4
add
push "\nload "
add
load 2
add
push "\nabs\nload "
add
load 3
add
push "\nabs\nmod\npush -1\nmul\njump rest_"
add
load 4
add
push "\npositive_"
add
load 4
add
push ":\nload "
add
load 2
add
push "\nload "
add
load 3
add
push "\nabs\nmod\nrest_"
add
load 4
add
push ":"
add
print
halt
emit55:
push "unsupported"
print
halt
