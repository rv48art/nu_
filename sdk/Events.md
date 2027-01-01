# nu_ event sessions

## Version 1.0.90

Use named slots for game scores, counters and app state. A declaration reserves a name and a numeric address from 0 to 4095. Use it above the first load or store. The compiler emits the existing numbered instructions, so native workers and the 84 symbols keep the same bytecode format.

    # @slot score 512
    push 21
    store @score
    load @score
    print
    halt

**Check without running** with `nu_.cmd check sdk/examples/Score.nu`. This compiles the source, checks operands and reports the count of instructions, constants and bytes. A successful check does not guarantee that all runtime paths are valid.

**Run a sequence** with `nu_.cmd events sdk/examples/Score.nu sdk/examples/Score.json`. On Linux in the extracted kit, replace `nu_.cmd` with `python3 -ISB tools/nu.py`. The output is 0, 8, 13, 10 and 0, each in a one-element array. The first field selects reset or change. The second field is the score change.

Each event starts with an empty stack. Inputs replace up to 512 low slots. Other slots keep their values. A successful halt commits the frame. The desktop reference session rolls back a failed frame, including array changes. A program must leave the stack empty. The Python API is `session = nu_language.Session(bytecode)`, followed by `session.event(0, 0)`, `session.event(1, 8)` and `session.reset()`. The CLI accepts local JSON files up to 1 MiB and 1,000 events. Use only trusted programs with this host interface. The Studio worker remains the place to run isolated one-shot programs.
