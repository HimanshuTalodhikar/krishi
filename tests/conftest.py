import os
import tempfile

# Isolated database for every test run (set before agri.db is imported).
os.environ["AGRI_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
