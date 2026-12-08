"""Per-episode contribution to Efficiency-Adjusted Success (unit interval)."""


def eas(success, reference_calls, actual_calls):
    if success is False:
        return 0.0
    if success is not True or reference_calls < 1 or actual_calls < 1:
        raise ValueError('Successful EAS needs positive reference and actual environment call counts')
    return min(1.0, reference_calls / actual_calls)
