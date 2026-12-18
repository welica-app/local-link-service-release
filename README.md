# Local short link service

A teammate wants to show a short link service in a demo on their own computer. A short link service turns a long web address into a short code. When someone visits the code, the service sends them to the long address. This is called a redirect.

The starter service has a fault. Its stats function reports how many redirects a code has had. But it keeps the first count it reports and goes on showing that old count after new redirects. Your work:

- finish the code that saves links
- finish the code that redirects
- write a test that catches the stats fault
- fix the fault
- show that the counts stay right after the service restarts
- hand over a version your teammate can check

All links, people and records here are made up for this project.

## 1. Tools you need

- **Python 3.11 or later.** Python is the programming language the service is written in. It is free and needs no account. You only need its standard library, which comes with it. Do not install extra packages.
- **Git.** Git is a tool that records each saved version of your files. Here it works only on your computer, with no account and no hosting.
- **An AI assistant for one task.** The documented online route is ChatGPT Free, a chat tool in a web browser. This route follows ChatGPT's own documentation. It was not tested live for this project. Using it without signing in is offered only in some places and at some times, so it may not be offered to you. If it asks you to sign in, sign in to the free account if you are allowed to. Save a copy of each prompt and reply, because a chat without sign-in is not kept. You must be at least 13, or the age at which you can agree to its terms where you live, if that is older. If you are under 18, you need permission from a parent or legal guardian. Check that it is available where you live on the [supported regions list](https://help.openai.com/en/articles/7947663-chatgpt-and-openai-api-supported-countries-and-territories). The task is short plain text. You do not need uploads, paid features or card details. If you cannot use ChatGPT, use the local route in the section **Using the AI assistant**.

## 2. Open a terminal in the starter folder

A terminal is a window where you type commands. Open it in the folder that holds `server.py`, `store.py` and `test_smoke.py`.

Check your Python version:

| System | Command |
| --- | --- |
| macOS and Linux | `python3 --version` |
| Windows | `py -3 --version` |

The version must be 3.11 or later. Use the same start, `python3` or `py -3`, in every command below.

## 3. First check: run the health test

The health route works before you change anything. Run:

| macOS and Linux | Windows |
| --- | --- |
| `python3 -m unittest discover -v` | `py -3 -m unittest discover -v` |

Then save the unchanged starter with Git:

```text
git --version
git init -b main
git config --local user.name "Demo Builder"
git config --local user.email "demo@example.invalid"
git add <files>
git commit -m "<message>"
git rev-parse HEAD
```

Replace `<files>` with the files to save and `<message>` with a short description. `git rev-parse HEAD` prints the ID of the commit you just made. A commit is one saved version. Keep each ID you will need in your handover.

## 4. First win: save a link

Trace how the create request reaches `create(code, target)` in `store.py`, then finish that method. Run the helper:

| macOS and Linux | Windows |
| --- | --- |
| `python3 demo_client.py` | `py -3 demo_client.py` |

It starts the server with a temporary database. It checks health, creates the link `map`, tries to add `map` again with a different address, then reads the saved row. You should see statuses 200, 201 and 409. The saved count for `map` should be 0 and its address should still be `https://example.invalid/maps`. Commit your work.

## 5. Later commands

Run your tests with the command in section 3. When create, resolve and stats all work, run the restart check:

| macOS and Linux | Windows |
| --- | --- |
| `python3 walkthrough.py --out restart_evidence.json` | `py -3 walkthrough.py --out restart_evidence.json` |

It starts the server, stops it, then starts it again with the same database file. You do not need to start or stop the server yourself.

When you check the handover, extract it into a new, separate folder. Keep your working folder as it is.

## Service contract

**Boundary.** The service listens only on `127.0.0.1`, which means your own computer. The computer chooses a free port. A destination must use HTTPS, have the host `example.invalid`, and have a path. The path starts with `/` and uses only the letters a to z or A to Z, the digits 0 to 9, `/`, `_` or `-`. A destination must not have a query (a part after `?`), a fragment (a part after `#`), a user name or a port. Tests read the `Location` header and never follow it. Do not change the HTTP code in `server.py` or the transaction code in `store.py`.

```text
test or helper --HTTP--> server.py --calls--> store.py --SQL--> SQLite file
                          (checks input)       (create, resolve, stats)
```

**Storage.** SQLite is a database kept in one file. The tables are:

- `links(code TEXT PRIMARY KEY, target TEXT NOT NULL, redirects INTEGER NOT NULL DEFAULT 0)`
- `events(client TEXT NOT NULL, minute INTEGER NOT NULL, code TEXT NOT NULL)`

Each accepted redirect adds one event and adds one to that code's saved count. The supplied transaction does both together. If the supplied failure hook stops it halfway, both tables stay as they were.

**Requests.**

| Request | Result |
| --- | --- |
| `GET /health` | 200, `{"status":"ok"}`, no writes |
| `POST /links` with JSON `code` and `target` | 201 and `{"code":...}`, saved with count 0. An existing code gives 409 and `{"error":"duplicate"}`. Bad values give 400 and `{"error":"invalid input"}`. Rejected requests change nothing. |
| `GET /s/{code}` | Needs exactly one `X-Demo-Client` header of 1 to 8 lowercase letters, using only a to z. A counted redirect gives 302, the saved address in `Location` and an empty body. A missing, repeated or invalid label gives 400 and `{"error":"invalid client"}`. An unknown code gives 404 and `{"error":"unknown code"}`. Failures write nothing. |
| `GET /stats/{code}` | 200 and `{"code":...,"redirects":...}` with the current saved count, no writes. An unknown code gives 404 and `{"error":"unknown code"}`. |

A code is 3 to 12 characters, using only the lowercase letters a to z and the digits 0 to 9. Each client may have five accepted redirects in one minute, across all codes. The sixth gives 429 and `{"error":"try next minute"}` and writes nothing. Each client has its own limit, and a new minute starts a new limit. An unknown code with a valid client label gives 404, even when that client has used all five redirects in that minute. The minute is fixed by the server option `--minute`, so you never wait.

**Store methods.** You finish `create(code, target)` and `resolve(code, client, minute)` and fix `stats(code)`. Read the comments in `store.py` for what each returns.

## Using the AI assistant

First write down the results you expect. Then ask the AI assistant to draft one or two unittest cases for stats freshness only. Paste only the stats code, the test helper interface and your expected results. Read the draft before you run it. Check each assertion, a line in a test that checks one result. Keep, change or reject each assertion, and write down why. Save your prompt and the unedited draft. The AI assistant only drafts text from the made-up material you paste. It gets no access to your files and no permission to run commands. Record everything in `ai_log_template.csv`.

### If you cannot use ChatGPT: local route

This route runs a small AI model on your own computer, with no account. It was run only on macOS on an arm64 computer. It was not run on Windows or Linux.

1. Open the [llama.cpp b13435 release](https://github.com/ggml-org/llama.cpp/releases/tag/b13435). llama.cpp is a program that runs an AI model on your computer. The release has ready-made archives for some computers only. For Windows, there are CPU archives for arm64 and x64 processors. For Ubuntu, there are archives for arm64 and x64 processors. For macOS, there is a ready-made archive only for Apple Silicon (arm64) computers. Download the archive that matches your operating system and processor. Extract the whole archive, and keep the library files next to the program. If no archive matches your computer, use the online route in the section **Using the AI assistant** instead. These steps were run and checked only on an Apple Silicon Mac.
2. Download the model file [qwen2.5-coder-0.5b-instruct-q4_k_m.gguf](https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF/blob/main/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf). It is 491,400,064 bytes. Save it next to the program.
3. Next to the program, make a file called `prompt.txt`. Put in it your expected results, the parts of this service contract you need, the supplied example inputs you need and the starter functions you need. All of these are made up.
4. Open a terminal in that folder and run the command for your system.

macOS and Linux:

```text
./llama-completion -m qwen2.5-coder-0.5b-instruct-q4_k_m.gguf --offline --device none --fit off -c 2048 --single-turn --simple-io --no-display-prompt -n 300 --temp 0.2 -f prompt.txt
```

Windows PowerShell:

```text
.\llama-completion.exe -m qwen2.5-coder-0.5b-instruct-q4_k_m.gguf --offline --device none --fit off -c 2048 --single-turn --simple-io --no-display-prompt -n 300 --temp 0.2 -f prompt.txt
```

The model writes a draft. It cannot open your files or run commands. Check the reply in the same way before you accept any test or change any code.

## About this data

The links, client labels and minutes in `fixture.json` were made for this project. They are not real people, accounts or websites.
