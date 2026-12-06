#!/bin/sh
# start from this folder so finder can launch the right makefile.
cd "$(dirname "$0")" && exec make run
