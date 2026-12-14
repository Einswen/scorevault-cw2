"""Deploy ScoreVault Logic Apps (SQL CRUD) and print trigger URLs."""
import json
import subprocess
import sys

SUB = "642e12fa-d44c-452e-9778-c1444cb1b2ae"
RG = "rg-scorevault-cw2"
LOC = "switzerlandnorth"
SQL_CONN = {
    "connectionId": f"/subscriptions/{SUB}/resourceGroups/{RG}/providers/Microsoft.Web/connections/scorevault-sql",
    "connectionName": "scorevault-sql",
    "id": f"/subscriptions/{SUB}/providers/Microsoft.Web/locations/{LOC}/managedApis/sql",
}
BLOB_CONN = {
    "connectionId": f"/subscriptions/{SUB}/resourceGroups/{RG}/providers/Microsoft.Web/connections/scorevault-blob",
    "connectionName": "scorevault-blob",
    "id": f"/subscriptions/{SUB}/providers/Microsoft.Web/locations/{LOC}/managedApis/azureblob",
}

SCHEMA = "https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#"
TABLE = "dbo.scores"


def base(trigger_inputs, actions):
    return {
        "location": LOC,
        "properties": {
            "state": "Enabled",
            "definition": {
                "$schema": SCHEMA,
                "contentVersion": "1.0.0.0",
                "parameters": {"$connections": {"type": "Object", "defaultValue": {}}},
                "triggers": {"manual": {"type": "Request", "kind": "Http", "inputs": trigger_inputs}},
                "actions": actions,
            },
            "parameters": {"$connections": {"value": {
                "scorevault-sql": SQL_CONN,
                "scorevault-blob": BLOB_CONN,
            }}},
        },
    }


TABLE_PATH = "/datasets/default/tables/@{encodeURIComponent(encodeURIComponent('dbo.scores'))}/items"
ROW_PATH = TABLE_PATH + "/@{encodeURIComponent(encodeURIComponent(string(triggerOutputs()?['queries']?['id'])))}"

response_ok = lambda body, code=200: {
    "type": "Response", "kind": "Http",
    "inputs": {"statusCode": code, "body": body, "headers": {"Content-Type": "application/json"}},
    "runAfter": {},
}

# ---------- RIA: GET /scores?id= ----------
ria = base(
    {"method": "GET", "schema": {}},
    {
        "Get_rows": {
            "type": "ApiConnection",
            "inputs": {
                "host": {"connection": {"name": "@parameters('$connections')['scorevault-sql']['connectionId']"}},
                "method": "get",
                "path": TABLE_PATH,
                "queries": {"$filter": "id eq @{triggerOutputs()?['queries']?['id']}", "$top": 1},
            },
            "runAfter": {},
        },
        "Has_result": {
            "type": "If",
            "expression": {"equals": ["@empty(body('Get_rows')?['value'])", False]},
            "actions": {"Return_row": {"type": "Response", "kind": "Http",
                "inputs": {"statusCode": 200, "body": "@first(body('Get_rows')?['value'])",
                           "headers": {"Content-Type": "application/json"}}, "runAfter": {}}},
            "else": {"actions": {"NotFound": {"type": "Response", "kind": "Http",
                "inputs": {"statusCode": 404, "body": {"error": "not found"},
                           "headers": {"Content-Type": "application/json"}}, "runAfter": {}}}},
            "runAfter": {"Get_rows": ["Succeeded"]},
        },
    },
)

# ---------- UIA: PUT /scores?id= ----------
uia = base(
    {"method": "PUT", "schema": {"type": "object"}},
    {
        "Update_row": {
            "type": "ApiConnection",
            "inputs": {
                "host": {"connection": {"name": "@parameters('$connections')['scorevault-sql']['connectionId']"}},
                "method": "patch",
                "path": ROW_PATH,
                "body": {
                    "title": "@{triggerBody()?['title']}",
                    "composer": "@{triggerBody()?['composer']}",
                    "instrument": "@{triggerBody()?['instrument']}",
                    "genre": "@{triggerBody()?['genre']}",
                    "difficulty": "@{triggerBody()?['difficulty']}",
                    "key_signature": "@{triggerBody()?['key_signature']}",
                    "license_type": "@{triggerBody()?['license_type']}",
                    "description": "@{triggerBody()?['description']}",
                },
            },
            "runAfter": {},
        },
        "Response": response_ok({"ok": True}),
    },
)

# ---------- DIA: DELETE /scores?id= ----------
dia = base(
    {"method": "DELETE", "schema": {}},
    {
        "Delete_row": {
            "type": "ApiConnection",
            "inputs": {
                "host": {"connection": {"name": "@parameters('$connections')['scorevault-sql']['connectionId']"}},
                "method": "delete",
                "path": ROW_PATH,
            },
            "runAfter": {},
        },
        "Response": {"type": "Response", "kind": "Http",
                     "inputs": {"statusCode": 204}, "runAfter": {"Delete_row": ["Succeeded"]}},
    },
)

# ---------- CIA: POST /scores ----------
cia = base(
    {"method": "POST", "schema": {"type": "object"}},
    {
        "Insert_row": {
            "type": "ApiConnection",
            "inputs": {
                "host": {"connection": {"name": "@parameters('$connections')['scorevault-sql']['connectionId']"}},
                "method": "post",
                "path": TABLE_PATH,
                "body": {
                    "title": "@{triggerBody()?['title']}",
                    "composer": "@{triggerBody()?['composer']}",
                    "instrument": "@{triggerBody()?['instrument']}",
                    "genre": "@{triggerBody()?['genre']}",
                    "difficulty": "@{triggerBody()?['difficulty']}",
                    "key_signature": "@{triggerBody()?['key_signature']}",
                    "license_type": "@{triggerBody()?['license_type']}",
                    "description": "@{triggerBody()?['description']}",
                    "status": "READY",
                },
            },
            "runAfter": {},
        },
        "Response": {"type": "Response", "kind": "Http",
                     "inputs": {"statusCode": 201,
                                "body": {"id": "@{body('Insert_row')?['id']}",
                                         "title": "@{body('Insert_row')?['title']}"},
                                "headers": {"Content-Type": "application/json"}},
                     "runAfter": {"Insert_row": ["Succeeded"]}},
    },
)

workflows = {"raa": None, "ria": ria, "uia": uia, "dia": dia, "cia": cia}
urls = {}
for name, wf in workflows.items():
    if name == "raa":
        continue
    path = f"/tmp/wf_{name}.json"
    json.dump(wf, open(path, "w"))
    subprocess.run([
        "az", "rest", "--method", "put", "--url",
        f"https://management.azure.com/subscriptions/{SUB}/resourceGroups/{RG}"
        f"/providers/Microsoft.Logic/workflows/scorevault-{name}?api-version=2019-05-01",
        "--body", "@" + path, "-o", "none",
    ], check=True)
    out = subprocess.run([
        "az", "rest", "--method", "post", "--url",
        f"https://management.azure.com/subscriptions/{SUB}/resourceGroups/{RG}"
        f"/providers/Microsoft.Logic/workflows/scorevault-{name}/triggers/manual/listCallbackUrl?api-version=2016-06-01",
    ], capture_output=True, text=True, check=True).stdout
    urls[name] = json.loads(out)["value"]
    print(name, "->", urls[name][:80], "...")

json.dump(urls, open("frontend/api.json", "w"), indent=1)
print("saved frontend/api.json")
