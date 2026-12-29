"""Publish the separately reviewed repeat pass on competing likely-match routes."""
import os

from .publish_likely_match import publish


if __name__=='__main__':
    os.umask(0o077)
    publish(repeat=True)
