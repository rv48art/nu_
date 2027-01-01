# nu_ SDK 1.0.90

This copy includes the SDK and the nu_ OS text frontend. See [the build guide](../BUILD.md) for portable commands. The notes below describe the installed Linux environment. Start with [Studio](Studio.md), the [84 symbols](Symbols.html), the [schema directory](NU_188.md) and the [optimiser](NU_189.md).

Run the included Signal.nu from the desktop with Ctrl + Enter, or use these commands.

    nu_ help
    nu_ demo
    nu_ run /usr/lib/nu-os/studio/Programs/Signal.nu
    nu-verify

The native sandbox returns 49 and 8 for Signal.nu. The first demonstration covers five compound operations. The operating system already supplies the runtime libraries. For building the distribution from source, follow the top-level build guide.

The SDK includes older experiments, research notes and tests. [Historical SDK notes](History.md) document earlier versions, including previous names, limitations and commands. The .md files in this directory retain their original scope. Security-sensitive extensions such as hardware keys, camera input and managed mounts require separate evaluation. No external audit has been performed.
