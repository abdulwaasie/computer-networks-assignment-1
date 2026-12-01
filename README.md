# Computer Networks Assignment 1

## Student Details
- Muhammad Abdul Waasie — 251201049 — DS-02
- Muhammad Saad Awan — 251201023 — DS-02
- GitHub username: abdulwaasie

## What is included
This folder contains the C++ source files for the networking lab tasks, the completed chat system, the evidence logs, the screenshots, and the assignment report PDF.

## Build
Use CMake on Linux or MSYS2:

```bash
cmake -S . -B build
cmake --build build -j 4
```

## Main programs
- hello
- daytime_server / daytime_client
- daytime_server2 / daytime_client2
- echo_server / echo_client
- web_server
- frame_server / frame_client
- thread_server
- select_server
- web_server_threaded
- chat_server / chat_client

## Important notes
- The screenshots in `evidence/screenshots/` are real terminal outputs from the test runs.
- The chat system was implemented according to requirements R1 to R11.
- The code was tested in Linux.
- The GitHub upload is still a manual final step.

## Suggested public repository
`https://github.com/abdulwaasie/computer-networks-assignment-1`

## Suggested git commands
```bash
git init
git add .
git commit -m "Computer Networks Assignment 1"
git branch -M main
git remote add origin https://github.com/abdulwaasie/computer-networks-assignment-1.git
git push -u origin main
```
