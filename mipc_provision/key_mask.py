"""Classify a Wi-Fi key read back from ccm_net_get.

On the lab camera a non-empty stored key came back as six asterisks.
An empty key came back with length 0. The star count is not the stored length.
"""


def classify_key_readback(stored, sent):
    stored = stored or ""
    if stored == "":
        return "empty"
    if set(stored) == {"*"}:
        return "masked"
    if stored == sent:
        return "equal"
    return "other"
