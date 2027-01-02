# WHY: lib/connect_shape.py

> Rationale for decisions in `tomo/scripts/lib/connect_shape.py` (spec 053 T3.2).
> Tells whether the discovery cache and `vault-config.yaml` have the shape `/connect` reads.

## WHY Check Before Reading

Both files can be valid YAML and still hold a number where a list belongs. The libraries that read them expect the right
shape and would end in a traceback. Catching every error around them would also hide real faults in the code.

Only values that `/connect` uses, and whose readers do not check them, stand here.

## WHY the Two Files Get Two Answers

The cache is written by `/explore-vault`. Whatever is wrong in it, the user runs that command again, so a wrong shape
counts as no cache. `vault-config.yaml` holds the user's own settings. The error names the key, so that the user finds it,
and never the value.

The cache is checked first: without it there is nothing to do, whatever the settings say.
