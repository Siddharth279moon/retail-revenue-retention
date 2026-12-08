# Source dataset

The source is [Online Retail II at the UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/502/online+retail+ii), created by Daqing Chen. UCI provides the actual download as [online_retail_II.zip](https://archive.ics.uci.edu/static/public/502/online%2Bretail%2Bii.zip), containing `online_retail_II.xlsx`. The source is licensed under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). Credit the creator and link to the source and license when sharing derived work. UCI's suggested citation is: Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D.

The download script records the UTC timestamp, file sizes, and SHA-256 hashes in [source_manifest.json](source_manifest.json). It keeps both the ZIP and workbook unchanged under `data/raw/`. The manifest is versionable; the source files are ignored by Git. It reuses files only after verifying every recorded size and hash. Refresh refuses to overwrite different raw bytes.

The [audit](../reports/data_quality_audit.md) is a source inspection. It does not clean rows or establish a revenue definition. Source column names remain unchanged in the workbook; the Python audit normalizes names only to locate columns while inspecting them.

To reproduce from the project root on Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe src\download_data.py
.\.venv\Scripts\python.exe src\audit_workbook.py
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

`requirements.in` lists the direct workbook-reader dependency. `requirements.lock.txt` records the exact direct and transitive packages resolved in the audited Python 3.13.7 environment. The lock file makes this phase reproducible; it should be revisited if Python changes.

If the download cannot reach UCI, place the official `online_retail_II.zip` from the URL above in `data/raw/` and run the download command when connectivity returns so the script can create and verify the manifest. Do not substitute a third-party workbook. A manual offline manifest workflow has not been implemented.
