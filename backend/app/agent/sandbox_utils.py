import json
import os

def get_all_clients():
    clients = []
    clients_dir = "data/clients"
    for client_id in os.listdir(clients_dir):
        path = os.path.join(clients_dir, client_id, "contact_record.json")
        if os.path.exists(path):
            with open(path, "r") as f:
                clients.append(json.load(f))
    return clients

def get_client(client_id):
    path = os.path.join("data/clients", client_id, "contact_record.json")
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    return None
