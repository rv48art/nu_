# nu_ language 1.0.89 for nu_ OS

Use the [symbol reference](Symbols.html) to search by name or logical ID and open any of 84 runnable examples. The [machine-readable catalog](symbols/catalog.json) gives the symbol files, logical IDs and private-use character mapping.

## First program

```text
# Start with a value, then transform and print it.
push 7
arc:relu-square
print
halt
```

This prints 49. Change 7 to −7 using an ASCII minus sign and the result becomes 0. Replace the second instruction with `arc:square-sqrt` and it becomes 7.

## Source rules

Save UTF-8 text with the .nu suffix. Each nonempty line contains one instruction or one label. A line beginning with # is a comment. Names are case-sensitive. A stack holds the intermediate results. In `push 8`, `push 3`, `sub`, the result is 5.

- `push` and `const` take a JSON integer, finite floating-point number or quoted string. The compiler allocates constants. The older SDK JSON format still uses explicit pool indices.
- `store 0` removes the top value and writes it into slot 0. `load 0` pushes it again. Slots range from 0 to 4095.
- `array 3` takes three values in their original order and pushes an array. A count of zero creates an empty array. A count above 4096 is invalid.
- Declare a label on its own line, such as `again:`. Use `jump again`, `jz again` to branch on a popped zero or false value, or `call again` to enter a function with local slots. Use `ret` to return and `halt` to end the program.
- All other commands take their inputs from the stack. Use `print` to pop and display a scalar. Index a vector or matrix to print an element.
- The parser accepts command names, the existing pattern names, the 25 geometric aliases, and a single private-use character at U+E000 plus the logical ID. Studio inserts readable source names and draws the corresponding SVG shapes below the editor. Raw private-use characters may require a font. Images and handwritten drawings are outside the parser.

## Type and read symbols

Both Nu Symbols and Nu Geometry are included in the fonts folder. The Linux desktop loads both automatically. Open Glyphs.nu from the Library and run it to get 81 and 8. Use the Glyphs menu to convert between names and raw private-use characters. Undo a conversion with Ctrl + Z.

Both fonts cover the same 59 code points. Nu Geometry substitutes the 25 geometric shapes at IDs 256 through 280. Switching the face leaves the code unchanged. Converting an alias to a character and back gives its canonical name. Keep the text original when the precise spelling matters.

## Named inputs in nu_ OS

A line of the form `# @input count` names the following `push` constant. The following program prints 49 by default.

```text
# @input count
push 7
arc:relu-square
print
halt
```

Save the program as `sample.nu`. Run `nu_ run sample.nu --arg count=9` to print 81. Use `nu_ build sample.nu result.nub --arg count=9` to bind the same value in the output file. Compiled programs contain their chosen constants. Pass inputs only when compiling source or running a source file.

A name starts with an ASCII letter or underscore followed by up to 62 letters, digits or underscores. Use each name once. The replacement needs the same type as its default. Use integers for `push 7`, decimal numbers for `push 7.0` and text for `push "Open"`. Quote a numeric string in the shell as `--arg 'code="123"'`. Values enter the constant pool as data. Existing opcode IDs, glyphs and VM formats remain unchanged.

Choose **Library → OS source** to inspect the programs that build and run this desktop. Run **Build.nu** to see a build plan, **Boot.nu** for the boot entries, or **Workspace.nu** for the application groups. The first two outputs from Build.nu give the requested virtual CPU count and guest RAM in MiB. In **Weave.nu**, the first output determines line opacity and each following pair gives one x and y coordinate.

    nu_ system
    nu_ system Build --arg edition=Open
    nu_ system Edition --arg edition=Hardware
    nu_ system Boot --arg loader=bios
    nu_ system Workspace --arg live=0
    nu_ system Firewall --source

These commands preview output. They cannot change installed settings. On a development computer the separate build adapter executes the approved build steps. Use the source and build-inputs directories supplied with the release.

## Executables

In a terminal on nu_ OS, start with the supplied examples.

    cp /usr/lib/nu-os/studio/Programs/*.nu .
    nu_ run Orbit.nu
    nu_ build Pulse.nu pulse.nub
    nu_ run pulse.nub
    nu_ reference pulse.nub

Keep the original source. Building from Terminal refuses to overwrite an existing output. The desktop and the run command use the native Linux worker inside a temporary Bubblewrap sandbox. The reference interpreter and direct SDK entry points are developer tools for trusted inputs.

The 1.0.89 optimiser compares eligible transformations, including five pairs of operations. It preserves control flow targets and counts a compound as two VM steps. Desktop builds compare the selected encoding with VM5, VM6, NP1 and compressed NZ1 alternatives that are applicable to this input. The smallest measured candidate wins. External NP2 schemas belong to the separate registry tools described in [NU_188.md](NU_188.md).

NP1 stores its three-byte tag, the varint byte length of the VM header and pool, that header and pool, the varint instruction count, one byte per opcode and a parameter block. Defaults are zero for every operand-bearing instruction. The schema follows the opcode stream. The block selects the full, sparse or default representation and uses the signed integer codec. NZ1 contains a single bounded zlib stream. The loader restores the exact VM bytes before Python or native execution. Files and expansion are limited to 1 MiB. For local .nub files, use nu_ run to select the correct loader.

The desktop builds plain local files. For authenticated containers see [the existing container guide](NU_181.md). The managed vault still requires Linux.
