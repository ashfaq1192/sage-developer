from sage_client import load_env_file, sage_get, sage_request


if __name__ == "__main__":
    load_env_file()

    # Example 1: Read (uses existing sage_get)
    contacts = sage_get("/contacts", params={"items_per_page": 20})
    print("Contacts status:", contacts.status_code, "total:", contacts.json().get("$total"))

    # Example 2: Write (e.g., create a test contact)
    # payload = {"contact": {"name": "Test Customer UK", "contact_type_ids": ["CUSTOMER"]}}
    # created = sage_request("POST", "/contacts", json=payload)
    # print("Create status:", created.status_code, created.text[:300])