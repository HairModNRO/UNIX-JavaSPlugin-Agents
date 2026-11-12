---
name: java-support
description: Use when decompiling, deobfuscating, or statically analysing Java/Android bytecode — reading .dex/.class/.jar/.apk, running jadx or CFR, recovering obfuscated code, hunting hardcoded URLs, endpoints, keys or protocol constants in decompiled sources, or repairing decompiler output into compilable Java.
---

# Java Support

## Overview

Java/Android reverse engineering is a pipeline: **container → bytecode → sources → meaning**.
Each stage has a preferred tool and a characteristic failure mode. Know which stage you are in;
most wasted effort comes from trying to read meaning out of a stage that hasn't been fixed yet.

**Core principle:** decompiled Java is a *lossy reconstruction*. Trust the control flow and the
string constants; distrust generics, variable names, and anything jadx marked as bad code.

## Pipeline

| Stage | Input | Tool | Output |
|---|---|---|---|
| Unpack | `.apk`/`.aab` | `unzip` (an APK is a zip) | `classes*.dex`, `assets/`, `lib/`, `res/` |
| Resources | binary `AndroidManifest.xml`, `resources.arsc` | `apktool d` | readable XML |
| Decompile (dex) | `classes*.dex` | **jadx** | `.java` sources |
| Decompile (jvm) | `.class`/`.jar` | **CFR**, Vineflower, Procyon | `.java` sources |
| Disassemble | `.dex` | `baksmali` (or `jadx --export-gradle` + smali) | `.smali` — exact, never wrong |
| Analyse | sources | grep / ripgrep, call-graph reading | meaning |

**Rule:** when decompiled Java looks impossible, drop to smali. Smali is a faithful
disassembly — it cannot lie about control flow the way a decompiler can.

## jadx — the workhorse

```bash
# whole APK at once (also extracts resources + manifest)
java -Xmx4g -jar jadx-all.jar -d out app.apk

# dex only, keep going on errors, rename obfuscated identifiers
java -Xmx4g -jar jadx-all.jar -d out \
     --show-bad-code --deobf --deobf-min 2 --threads-count 8 \
     classes.dex classes2.dex

# emit a Gradle skeleton instead of a flat src tree
java -jar jadx-all.jar --export-gradle -d out app.apk
```

Flags that matter:
- `--show-bad-code` — emits methods jadx failed on as commented bytecode instead of dropping
  them. **Always on for analysis**; those are often the interesting methods.
- `--deobf` — maps single-letter obfuscated names to stable generated names. Without it,
  `a.a.a.a` collisions make navigation impossible. With it, names change between runs, so pin
  one output directory and stick to it.
- `--deobf-min N` — names shorter than N get renamed. `2` renames `a`, `ab`; leaves `foo`.
- `-Xmx4g` — dex decompilation is memory hungry; OOM shows up as silent missing classes.

Exit code is nonzero when *any* class failed. That is normal for real apps — check the output
tree, not the exit code.

## Reading obfuscated code

Obfuscators (ProGuard/R8/DexGuard) rename but cannot rename:

- **String literals** — URLs, format strings, log tags, SharedPreferences keys, JSON field names
- **Framework entry points** — `onCreate`, `run`, `handleMessage`, anything overriding an SDK class
- **Reflection targets** — `Class.forName("...")` names survive as strings
- **Native symbols** — JNI method names in `.so` (`Java_com_pkg_Class_method`)
- **Resource names** — `res/values/public.xml` after apktool

So: **anchor on strings and framework overrides, then walk the call graph outward.**

```bash
# every string that looks like a URL
rg -o 'https?://[^"'"'"' ]+' out/sources --no-filename | sort -u

# path fragments when the host is injected at runtime
rg -n '"/[a-z0-9_]+/"|\.png"|\.jpg"' out/sources

# the classic Android networking surfaces
rg -n 'HttpURLConnection|OkHttpClient|URLConnection|openStream|DataInputStream|Socket\(' out/sources
```

## Hunting network endpoints — order of operations

1. **Literal URLs.** `rg 'https?://'`. Fastest win. If found, done.
2. **Host held in a field.** Grep the path fragment (`"/icon"`, `"img/"`, `".png"`) and look at
   what it is concatenated with. The other operand names the field holding the host.
3. **Host from config/protocol.** Trace that field's writers (`rg 'fieldName\s*='`). It is
   usually assigned in a login-response or config-message handler — the base URL is server-sent.
4. **Host in native code.** If nothing in Java, the URL lives in the `.so`:
   `strings -a lib/arm64-v8a/*.so | rg 'https?://'`.
5. **Host in resources.** `res/values/strings.xml` after apktool, or `assets/` config files.

Do all five before concluding "there is no endpoint" — step 3 and 4 are where real games hide it.

## Repairing decompiler output into compilable Java

Known jadx breakages and their fixes:

| Symptom | Cause | Fix |
|---|---|---|
| `/* JADX WARNING: ... */` + raw bytecode comment | method decompile failed | read the smali, hand-write the method, or stub it |
| `switch` on `String` with `hashCode()` + `equals` | desugared string switch | rewrite as `if/else if` chain |
| `Object` where a generic type belongs | erasure | add casts, or re-add the type parameter |
| `access$000(...)` | synthetic accessor for a private member | inline to the real field/method |
| unreachable `throw` after a `return` | exception-table reconstruction | delete the dead code |
| duplicate class names differing by case | Windows filesystem collision | rename one; keep a mapping note |
| missing `super()` in a constructor | implicit | add it |

**Strategy:** do not try to compile everything. Compile the module you actually need. Ad SDKs,
analytics, and billing packages can be stubbed out or deleted wholesale.

## Java for reading protocol code

Recognising these idioms tells you the wire format without any documentation:

```java
DataInputStream / DataOutputStream   // big-endian binary protocol
readUnsignedByte() readShort() readUTF()   // field-by-field message layout
new String(bytes, "UTF-8")           // text payload
Base64.decode(...)                   // obfuscated-but-not-encrypted payload
Cipher.getInstance("AES/CBC/PKCS5Padding")  // key is nearby, usually a literal
GZIPInputStream / InflaterInputStream       // compressed payload
```

A `switch (cmd)` over an int/byte read from a stream is the message dispatcher — that switch is
the protocol specification. Read it top to bottom; it names every server command.

## Common Mistakes

- **Believing jadx over smali.** When they disagree, smali is right.
- **Grepping only `https://`.** Legacy Asian mobile games are overwhelmingly plain `http://`,
  and the manifest's `usesCleartextTraffic` confirms it.
- **Ignoring `--show-bad-code`.** The methods jadx chokes on are frequently the obfuscated,
  security-relevant ones.
- **Trying to compile the whole decompiled tree.** Scope to the module you need.
- **Re-running jadx with `--deobf` into a fresh directory mid-analysis.** Generated names shift
  and every note you took becomes stale. One output dir, one run.
- **Missing `classes2.dex`.** Multidex apps split code; decompiling only `classes.dex` silently
  loses half the app.

## Quick Reference

```bash
unzip -o app.apk -d apk_out                 # APK is a zip
apktool d app.apk -o apktool_out            # readable manifest + resources
java -Xmx4g -jar jadx-all.jar -d src_out --show-bad-code --deobf classes.dex classes2.dex
rg -o 'https?://[^"]+' src_out | sort -u    # endpoint sweep
strings -a lib/arm64-v8a/*.so | rg 'http'   # endpoints hidden in native code
```
