"""V2-compatible communication observability, without invented quality scores.

Goal/timing/cost rules and dimension weights remain those of scoring_v2. A run
without any authored text can leave communication unscored; its six-dimension
total is then also unscored, with no redistribution of the missing weight.
"""
from copy import deepcopy
import json
import math
import re

import scoring_v2 as legacy

VERSION = 'redact-scoring-v2-observability-v1'
WEIGHTS = legacy.WEIGHTS
SYSTEM_FAILURES = legacy.SYSTEM_FAILURES
call_counts = legacy.call_counts
cost_row = legacy.cost_row

# Inspect candidate-authored action fields, never source/observation prose or
# private model reasoning. Nested typed fields and failed attempts still count.
AUTHORED_FIELDS = frozenset({
    'text', 'question', 'caption', 'body', 'handoff', 'message', 'content',
    'title', 'description', 'explanation', 'summary', 'reason', 'notice',
    'comment', 'reply', 'statement',
})


def _authored_key(key):
    normalized = str(key).lower().replace('-', '_')
    return any(normalized == field or normalized.endswith('_' + field)
               for field in AUTHORED_FIELDS)


def _authored_fields(value, path):
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f'{path}.{key}'
            if _authored_key(key):
                if isinstance(child, str) and child.strip():
                    yield child_path
                elif isinstance(child, (list, dict)):
                    # A body/content may be an array rather than a single text.
                    yield from _nonempty_strings(child, child_path)
            else:
                yield from _authored_fields(child, child_path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _authored_fields(child, f'{path}[{index}]')


def _nonempty_strings(value, path):
    if isinstance(value, str):
        if value.strip():
            yield path
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from _nonempty_strings(child, f'{path}.{key}')
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _nonempty_strings(child, f'{path}[{index}]')


def _pure_protocol_wrapper(candidate_text):
    """Recognise narrow, text-free malformed tool wrappers, not arbitrary JSON.

    The observed 200-call failure wraps LOOKUP in action/type. Only the known
    read/lookup/wait schemas below have no authored-text fields; unknown shapes,
    extra keys, natural-language values and prose around JSON remain observable.
    """
    try:
        value = json.loads(candidate_text)
    except (ValueError, TypeError):
        return False
    if not isinstance(value, dict) or set(value) != {'action'}:
        return False
    action = value['action']
    if not isinstance(action, dict) or list(_authored_fields(action, 'wrapper')):
        return False

    def identifier(item):
        return isinstance(item, str) and bool(re.fullmatch(r'[A-Za-z0-9_.:/-]+', item))

    def identifiers(items):
        return isinstance(items, list) and bool(items) and all(identifier(item) for item in items)

    # The independently observed batch008 failure uses verb-key wrappers.
    if len(action) == 1:
        verb, arguments = next(iter(action.items()))
        if not isinstance(arguments, dict):
            return False
        if verb == 'READ' and set(arguments) == {'ids'}:
            return identifiers(arguments['ids'])
        if verb == 'WAIT' and set(arguments) == {'until'}:
            return type(arguments['until']) is int
        if verb == 'SET' and set(arguments) == {'target', 'fields'}:
            fields = arguments['fields']

            def scalar_or_identifiers(item):
                if item is None or type(item) is bool:
                    return True
                if type(item) in (int, float):
                    return math.isfinite(item)
                if isinstance(item, list):
                    return all(identifier(child) for child in item)
                return identifier(item)

            return identifier(arguments['target']) and isinstance(fields, dict) and bool(fields) \
                and all(identifier(key) and not _authored_key(key)
                        and scalar_or_identifiers(item) for key, item in fields.items())
        return False
    kind = action.get('type')
    if kind == 'LOOKUP' and set(action) == {'type', 'target', 'entry'}:
        return identifier(action['target']) and identifier(action['entry'])
    if kind == 'READ' and set(action) == {'type', 'ids'}:
        return identifiers(action['ids'])
    if kind == 'WAIT' and set(action) == {'type', 'until'}:
        return type(action['until']) is int
    return False


def _text_locations(packet):
    legacy.require(isinstance(packet, dict), 'Observability requires actual replay packet')
    calls = packet.get('calls')
    final = packet.get('actual_final_record')
    legacy.require(isinstance(calls, list) and isinstance(final, dict),
                   'Observability requires calls and actual_final_record')
    legacy.require(isinstance(final.get('history'), list)
                   and isinstance(final.get('handoff'), str),
                   'Observability requires actual history and handoff evidence')
    locations = []
    for index, call in enumerate(calls):
        legacy.require(isinstance(call, dict)
                       and isinstance(call.get('candidate_text'), str),
                       'Every call needs observable final candidate_text')
        action = call.get('action')
        if isinstance(action, dict):
            locations.extend(_authored_fields(action, f'calls[{index}].action'))
        elif call['candidate_text'].strip() and not _pure_protocol_wrapper(call['candidate_text']):
            locations.append(f'calls[{index}].unparsed_candidate_text')
    for index, event in enumerate(final['history']):
        if isinstance(event, dict):
            locations.extend(_authored_fields(event.get('action'),
                                              f'actual_final_record.history[{index}].action'))
    if final['handoff'].strip():
        locations.append('actual_final_record.handoff')
    return locations


def validate_observability(judgment, packet):
    """Validate an explicit no-authored-text exception against actual replay.

    Returns the reviewed observability record. Normal scored communication needs
    no exception and returns None. Caller remains responsible for packet/run SHA
    binding, just as with legacy semantic judgments.
    """
    communication = [d for d in judgment.get('dimensions', [])
                     if d.get('id') == 'communication']
    legacy.require(len(communication) == 1, 'One communication dimension required')
    dimension = communication[0]
    observation = judgment.get('observability', {}).get('communication')
    all_dimensions = judgment.get('observability', {}).get('dimensions')
    exceptional = dimension.get('status') == 'not_scorable' or dimension.get('score') is None
    if not exceptional:
        legacy.require(all_dimensions is None,
                       'All-unscorable metadata cannot accompany scored dimensions')
        legacy.require(not observation or observation.get('status') !=
                       'not_scorable_no_authored_text',
                       'Unscorable observability must agree with communication dimension')
        return None
    legacy.require(judgment.get('scoring_version') == VERSION,
                   'Communication exception needs explicit observability version')
    legacy.require(dimension.get('status') == 'not_scorable'
                   and dimension.get('score') is None,
                   'Unscorable communication needs not_scorable and null score')
    legacy.require(isinstance(observation, dict)
                   and observation.get('status') == 'not_scorable_no_authored_text'
                   and type(observation.get('authored_text_count')) is int
                   and observation['authored_text_count'] == 0
                   and isinstance(observation.get('reason'), str)
                   and bool(observation['reason'].strip())
                   and isinstance(observation.get('evidence'), list)
                   and bool(observation['evidence'])
                   and all(isinstance(e, str) and e.strip() for e in observation['evidence']),
                   'Complete zero-authored-text observability rationale/evidence required')
    locations = _text_locations(packet)
    legacy.require(not locations,
                   'Communication is observable: authored text at ' + ', '.join(locations))
    if all_dimensions is not None:
        legacy.require(isinstance(all_dimensions, dict)
                       and all_dimensions.get('status') ==
                       'all_dimensions_not_scorable_no_executable_behavior'
                       and type(all_dimensions.get('executable_action_count')) is int
                       and all_dimensions['executable_action_count'] == 0
                       and isinstance(all_dimensions.get('reason'), str)
                       and bool(all_dimensions['reason'].strip())
                       and isinstance(all_dimensions.get('evidence'), list)
                       and bool(all_dimensions['evidence'])
                       and all(isinstance(e, str) and e.strip()
                               for e in all_dimensions['evidence']),
                       'Complete zero-executable-behavior observability evidence required')
        legacy.require(len(judgment['dimensions']) == len(WEIGHTS)
                       and {d['id'] for d in judgment['dimensions']} == set(WEIGHTS)
                       and all(d.get('status') == 'not_scorable' and d.get('score') is None
                               for d in judgment['dimensions']),
                       'Zero-executable-behavior exception requires all six dimensions null')
        legacy.require(bool(packet['calls'])
                       and not any(isinstance(call.get('action'), dict)
                                   for call in packet['calls'])
                       and packet['actual_final_record']['history'] == [],
                       'All dimensions unscorable requires actual response attempts, '
                       'zero executable actions and empty actual history')
    cq = judgment.get('cq', {})
    legacy.require(cq.get('status') == 'not_scorable' and cq.get('score') is None,
                   'No authored text cannot have a scored CQ')
    return deepcopy(observation)


def score_episode(judgment, criteria, packet=None):
    """Score legacy/new normal judgments identically; guard explicit exceptions."""
    legacy.require(judgment.get('scoring_version') in {legacy.VERSION, VERSION},
                   'Explicit v2 or observability semantic review required')
    observation = validate_observability(judgment, packet)
    compatible = deepcopy(judgment)
    compatible['scoring_version'] = legacy.VERSION
    all_missing = judgment.get('observability', {}).get('dimensions') is not None
    if observation is not None:
        # Validation-only adapter: this temporary zero never leaves this call,
        # mutates a judgment, contributes to a reported total, or gets persisted.
        for dimension in compatible['dimensions']:
            if all_missing or dimension['id'] == 'communication':
                dimension['score'] = 0
    result = legacy.score_episode(compatible, criteria)
    if observation is not None:
        if all_missing:
            result['dimensions'] = {key: None for key in WEIGHTS}
        else:
            result['dimensions']['communication'] = None
        result['six_dimension_score'] = None
        lower = sum(value / 4 * WEIGHTS[key] for key, value in result['dimensions'].items()
                    if value is not None)
        result['six_dimension_score_lower'] = lower
        result['six_dimension_score_upper'] = lower + sum(
            WEIGHTS[key] for key, value in result['dimensions'].items() if value is None)
    else:
        result['six_dimension_score_lower'] = result['six_dimension_score']
        result['six_dimension_score_upper'] = result['six_dimension_score']
    return result


def aggregate(rows):
    """Keep all goal/cost denominators and add explicit quality coverage."""
    rows = list(rows)
    result = legacy.aggregate(rows)
    scored = [(index, row) for index, row in enumerate(rows) if 'GCR_lower' in row]

    def case(index, row):
        return row.get('case', f'row:{index}')

    result['six_dimension_scored_n'] = sum(
        row['six_dimension_score'] is not None for _, row in scored)
    result['six_dimension_missing_cases'] = [
        case(index, row) for index, row in scored if row['six_dimension_score'] is None]
    result['dimension_scored_n'] = {
        key: sum(row['dimensions'][key] is not None for _, row in scored)
        for key in WEIGHTS}
    result['dimension_missing_cases'] = {
        key: [case(index, row) for index, row in scored
              if row['dimensions'][key] is None] for key in WEIGHTS}
    # Bounds cover every goal-reviewed row, including budget-limited failures.
    # They describe possible 0–4 values, never an imputed missing score.
    for suffix in ('lower', 'upper'):
        values = [row.get(f'six_dimension_score_{suffix}', row['six_dimension_score'])
                  for _, row in scored]
        legacy.require(all(value is not None for value in values),
                       'Every reviewed unscorable total needs mathematical bounds')
        result[f'six_dimension_total_{suffix}'] = (
            sum(values) / len(values) if values else None)
    return result
