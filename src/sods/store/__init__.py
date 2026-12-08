'''The store: paths, SQLite metadata, NARs, references, closure, GC.

Implemented in M1.  Nothing above this layer may write to the store directly;
all store effects go through the ``Store`` protocol.
'''
