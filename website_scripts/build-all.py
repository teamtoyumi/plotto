#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import subprocess

configs = [
    "config-mf.txt",
    "config-fm.txt",
]

for config in configs:
    cmd = ["python3", "build.py", "--config", config]
    subprocess.call(cmd)
