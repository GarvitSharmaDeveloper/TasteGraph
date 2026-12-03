# TasteGraph

TasteGraph is a Streamlit app backed by Neo4j. It imports the cleaned user profiles from `data/cleaned_users.jsonl` and stores account credentials as salted PBKDF2 password hashes. Passwords are never stored in plaintext.

## Set up Neo4j

Create a Neo4j Aura instance or start a local Neo4j database. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`, then fill in your URI, database username, database password, and database name. For Aura, use the `neo4j+s://...` URI shown with the instance credentials. A local database often uses `bolt://localhost:7687`.

The cleaned dataset contains user IDs, unique usernames, names, and profile data, but it has no usable email addresses or passwords. On the first app start, TasteGraph imports those profiles into Neo4j. A dataset user activates their profile from Sign up by entering the existing username and matching full name, adding an email address, and creating a password. After activation, they can log in with their username or email. New users create their own account the same way.

Dataset username and full name are a convenience check, not proof of identity. Add email verification before using dataset-profile activation for a public service.

## Run the app

```powershell
python -m pip install -r requirements.txt
python -m streamlit run first_screen.py
```

Keep `.streamlit/secrets.toml` private. It is excluded by `.gitignore`; never commit database credentials.
