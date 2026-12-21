#!/usr/bin/env python3
"""Relay to `pre_bash.py` (branch guard only) for sessions started before ion-repo#T-183."""

import pre_bash

pre_bash.main(guard=True, rtk=False)
