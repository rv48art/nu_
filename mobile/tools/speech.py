# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a narrow microphone bridge. Only the two supported ABIs are embedded."""
from pathlib import Path
import os,hashlib,zipfile
AAR="vosk-android-0.3.75.aar"
MODEL="vosk-model-small-en-us-0.15.zip"
PINS={AAR:"ab2f8b91ac8051561aa325546b35fed9a68b36b8121bac5c6fb927525c4adfad",
      MODEL:"30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498"}
TRIPLES={"arm64-v8a":"aarch64","x86_64":"x86_64"}

def speech(z,folder,tools,abis,obj,put,run):
    for name,pin in PINS.items():
        with (folder/name).open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=pin:raise ValueError("Unexpected speech input "+name)
    rows=[]
    with zipfile.ZipFile(folder/MODEL) as model:
        for record in model.infolist():
            if record.is_dir():continue
            if not record.filename.startswith(MODEL[:-4]+"/"):raise ValueError("Invalid archive")
            name=record.filename.split("/",1)[1]
            data=model.read(record)
            rows.append(hashlib.sha256(data).hexdigest()+" "+str(len(data))+" "+name)
    listing=obj/"speech-files.txt"
    listing.write_text("\n".join(sorted(rows))+"\n",encoding="utf-8",newline="\n")
    put(z,listing,"assets/speech-files.txt")
    put(z,folder/MODEL,"assets/speech.zip")
    compiler=tools/("clang.exe" if os.name=="nt" else "clang")
    with zipfile.ZipFile(folder/AAR) as aar:
        for abi in abis:
            native=obj/abi
            native.mkdir(exist_ok=True)
            vosk=native/"libvosk.so"
            vosk.write_bytes(aar.read("jni/"+abi+"/libvosk.so"))
            lib=native/"libnu_ear.so"
            run(compiler,"--target="+TRIPLES[abi]+"-linux-android28","-std=c17","-O2","-fPIC","-shared","-fvisibility=hidden",
                "-Werror","-fstack-protector-strong","-D_FORTIFY_SOURCE=2","-Wl,-z,relro,-z,now,-z,noexecstack,-z,max-page-size=16384",
                "-Wl,--no-undefined,--build-id=sha1,-soname,libnu_ear.so","-s",Path(__file__).resolve().parents[1]/"native/ear.c",vosk,"-o",lib)
            for path in (vosk,lib):put(z,path,"lib/"+abi+"/"+path.name)
