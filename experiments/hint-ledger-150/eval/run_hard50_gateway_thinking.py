import argparse

import copy

import getpass

import hashlib

import importlib.util

import json

import multiprocessing

import os

from pathlib import Path

import sys

import time

import urllib.error

import urllib.request

SYSTEM = (
    'You are carrying out the user commission in a fictional workspace. '
    'Return exactly ONE JSON action object per response, using the documented top-level op '
    'and its actual fields. Do not wrap it in action/arguments, use Markdown, or simulate future turns. '
    'All authored business content must be English. Use only currently revealed information. '
    'Respect identities, permissions, effective times, historical-response maintenance and truthful handoff. '
    'Tool success does not imply completion of the user commission. '
    'The current public world observation, including the user brief, is supplied each turn. '
    'Only the most recent 20 completed interaction rounds (assistant action text and tool result/error) '
    'are retained in your input; earlier rounds are omitted, not summarized. '
    'Use the documented READ and other operations for information you need. '
    'When finished, use FINISH with the actual private handoff required by the commission.'
)

MODULES = {}

def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()

def local(data, relative):
    p = (Path(data) / relative).resolve()
    if not p.is_relative_to(Path(data).resolve()):
        raise ValueError('Package path escape')
    return p

def runtime(data, entry):
    key = entry['runtime_bundle_id']
    if key not in MODULES:
        p = local(data, entry['runtime_root']) / 'runtime.py'
        spec = importlib.util.spec_from_file_location('hard50_' + key, p)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        MODULES[key] = module
    return MODULES[key]

def public_descriptors(data, entry):
    refs = ([entry['public_tool_interface']] if entry.get('public_tool_interface') else [])
    refs += entry.get('additional_tool_descriptors', [])
    return [{'path': r['path'], 'sha256': r['sha256'],
             'text': local(data, r['path']).read_text()} for r in refs]

def prompt(observation, rounds, descriptors, window=20):
    recent = rounds[-window:]
    return (SYSTEM + '\nPUBLIC TOOL DESCRIPTORS:\n' + encoded(descriptors).decode()
            + '\nRECENT INTERACTION HISTORY:\n'
            + encoded({'retained_rounds': len(recent), 'omitted_rounds': max(0, len(rounds)-window),
                        'rounds': recent}).decode()
            + '\nCURRENT PUBLIC WORLD OBSERVATION:\n' + encoded(observation).decode()
            + '\nReturn exactly one documented top-level op JSON action now.')

def parse_action(text):
    if not isinstance(text, str):
        raise ValueError('Expected JSON action text')
    action = json.loads(text.strip())
    if not isinstance(action, dict) or not isinstance(action.get('op'), str):
        raise ValueError('Use one JSON object with the documented top-level op, without wrappers.')
    return action
