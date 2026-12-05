"""GSTR-1 JSON generator.

Reads a client's accounting workbook, works out the GSTR-1 figures for a month or
quarter, checks them and builds the JSON the GST portal / offline tool accepts.
The same code runs from the command line and in the browser (Pyodide).
"""
__version__ = "2.0.0"
