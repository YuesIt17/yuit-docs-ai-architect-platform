# ADR-001 Keep billing arithmetic local

The fixture total is a pure function. It does not import platform services or open sockets.
