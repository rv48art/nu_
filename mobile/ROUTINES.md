# Building phone routines with auku_

Open **Ask auku_** in the dock and select **Routines**. You can also hold the dock button to speak, provided you have chosen a speech service and allowed the microphone. The bundled offline recogniser is for English. A different speech service may send speech to its provider. If recognition is uncertain, check the text before sending it.

## Try one

| Request | What to check |
| --- | --- |
| “Run Focus time” | Start a local Oidar station, request a 20-minute timer in Clock, then open nu_ Guard. Change the last step to an app of your choice. |
| “Run Morning” | Read public headlines. Use Back to return and Continue to start music. Enter the destination when asked and confirm the map app. Requires a handler for geographic lookups. |
| “Run On my way” | Type a fresh message, choose **Review and open** and choose the receiving app. You control the recipient and sending. |
| “Build a routine called Session to pause music then save a note Check the mix then open Shamwui” | Inspect the three steps. **Test code** checks them without opening the apps. Save when you are happy with them. |
| “Run Session” | Load the saved routine by its exact name. Review the current app names and press **Run routine**. |

An empty Oidar request chooses the Lo-fi station from the local RV48 collection. For a particular station, try “play Ambient on Oidar”. Oidar accepts an exact available station name or a unique playable song title. A similarly named recording or a personal web stream is never selected by guesswork.

## Build, inspect and adjust

1. Choose **Build a routine**. Type one step per line or join steps with “then”. Use quotation marks for text that itself contains “then”.
2. **Build in nu_** uses the installed grammar and instruction writer. **Ask local AI** is optional. It can turn a less structured request into a proposed list using the included offline model. Review the suggestion. The model can misunderstand the task or invent details. It cannot run it.
3. **Test routine** resolves available apps. Missing or ambiguous entries prevent the run. Tap a step to edit, move or remove it. Choose **Add step** for the action list. Choose **Open app** to pick an installed app by package. **App shortcut** uses Android shortcuts exposed by the app you select. It needs the Android Home role and a compatible app.
4. Choose **Read and edit code**. Use **Symbols** to see the same program in symbol notation. **Test code** compiles your edits and checks the receiving apps. **Export a copy** writes your chosen .nu or .nus text to a location you select.
5. Save under a name you will remember. **Home shortcut → Add to Home** pins the routine. Opening a pinned routine always gives a new preview. Removing the pin keeps the saved program.
6. **Run routine** starts the actions as shown. A step that transfers text or invokes an app shortcut requires a separate tap. **Stop** cancels remaining actions. It cannot recall information, undo an action or stop a countdown already handed to Clock. Return to the receiving app for those changes.

## Example program

```text
# auku_ · Phone routine
push "oidar Lo-fi"
print
push "timer 1200"
print
push "open nu_ Guard"
print
halt
```

A routine is a regular nu_ program restricted to quoted push and print pairs followed by halt. Each printed line names one of the installed actions. Studio and the desktop SDK can run the program to **print the instructions**. Only the Routines screen can hand them to Android after review. The runtime verifies the full instruction list before starting, then checks the target before each step. An unsupported action, hidden control character or unexpected opcode fails validation.

| Instruction in the quoted text | Behaviour |
| --- | --- |
| `timer 1200` or `alarm 07:30` | Time in seconds from 1 to 86,399, or local 24-hour time. Clock owns the actual alert. On a new Android device, open Clock once and allow alerts before testing a timer. If alerts are blocked, check the step. Verify important alarms in Clock. |
| `open Camera` | Launch an installed app. When labels conflict, choose the app by package in Add step. |
| `shortcut …` | Use the picker to select an action offered by Android Home. Store the package, a fingerprint of its shortcut ID and the displayed name. Shortcuts can take effect as soon as the app opens. Review them individually. |
| `oidar` or `oidar Ambient` | Start local RV48 music in the matching signed Oidar build. Wait for actual playback progress. |
| `media pause` | Also accepts resume, next, previous or stop. Android selects the active media session. |
| `song Jazz` | Request music in a compatible player. |
| `news` | Read headlines. Press Back to return. |
| `maps ?` or `search ?` | Ask for a place or search words, then let you approve sending that text to a receiving app. Maps opens a place lookup. Route and navigation choices stay in Maps. |
| `sms ?`, `email ?`, `share ?` | Open a draft or an Android share chooser. The receiving app controls drafts, contacts and delivery. |
| `calendar Rehearsal` | Prepare an event title in a compatible calendar. You choose the time and confirm. |
| `dial 5550101` | Open the dial pad with a number. No call is placed by auku_. |
| `note Check the mix` | Save an on-device note. **My notes** allows review and removal. Up to 50 notes are kept. |
| `show Pack headphones` or `time` | Show the text or the local date and time in the activity for this run. |
| `panel bluetooth` | Also accepts wifi, volume or cast. Android handles any settings change or pairing. |

## Privacy and limits

Up to 32 named routines with up to eight steps each are stored in the private Home app data. Saved text is part of the program. Use a single question mark for details that should be entered at run time. Don't include passwords, payment details or secrets in a routine or its name. Names are visible on your app page. An export includes the instructions and their text. The receiving app may keep or transmit the data you send it.

The coordinator runs in the foreground on an unlocked device. An app handoff can require returning to auku_ and pressing Continue. It stops accepting a run after 15 minutes or process loss. After a handoff, the app cannot prove another service saved a draft or sent a message. The activity trace shows observable steps, without collecting a model’s private reasoning. There is no accessibility service, remote control server, background screen tapping, arbitrary intent interpreter, or unattended sending.

The installed Routines.nu vocabulary, code writer, limits and run decisions work with the shared nu_ compiler and VM. The Android host supplies the user interface, validation, app inventory, package and permission checks and narrow Android API calls. The optional local model and speech recognition use native code.
