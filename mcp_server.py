"""
ClearFi Finance MCP Server.

Give your AI assistant access to your financial data — accounts, transactions,
bills, scheduled payments, and spending analysis. Works with Claude Desktop,
Claude Code, or any MCP-compatible client.

The server connects to the ClearFi REST API over HTTPS. No database access
needed — just an API URL and API key.

Usage:
    API_URL=https://aifinancial.thehandle.app/api API_KEY=gcal_... python mcp_server.py

Install:
    pip install fastmcp httpx
"""

import logging
import os
import sys
from datetime import date, timedelta
from typing import Optional

import httpx
from fastmcp import FastMCP

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration from environment
API_URL = os.environ.get("API_URL", "https://aifinancial.thehandle.app/api").rstrip("/")
API_KEY = os.environ.get("API_KEY", "")

mcp = FastMCP(
    "ClearFi Finance",
    instructions="Access your financial data — accounts, transactions, bills, and spending analysis.",
)


# ============================================
# HTTP client helper
# ============================================


def _headers() -> dict:
    """Auth headers for API requests."""
    return {"X-API-Key": API_KEY}


async def _get(path: str, params: dict = None) -> dict | list | None:
    """Make a GET request to the API. Returns parsed JSON or None on error."""
    url = f"{API_URL}{path}"
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(url, headers=_headers(), params=params)
            if resp.status_code == 401:
                return {"error": "Authentication failed. Check your API_KEY."}
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error(f"API error {e.response.status_code}: {e.response.text}")
        return {"error": f"API returned {e.response.status_code}"}
    except httpx.ConnectError:
        logger.error(f"Cannot connect to {API_URL}")
        return {"error": f"Cannot connect to {API_URL}. Is the server running?"}
    except Exception as e:
        logger.error(f"Request failed: {e}")
        return {"error": str(e)}


async def _post(path: str, json_data: dict = None) -> dict | None:
    """Make a POST request to the API."""
    url = f"{API_URL}{path}"
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(url, headers=_headers(), json=json_data or {})
            if resp.status_code == 401:
                return {"error": "Authentication failed. Check your API_KEY."}
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error(f"API error {e.response.status_code}: {e.response.text}")
        return {"error": f"API returned {e.response.status_code}"}
    except httpx.ConnectError:
        logger.error(f"Cannot connect to {API_URL}")
        return {"error": f"Cannot connect to {API_URL}. Is the server running?"}
    except Exception as e:
        logger.error(f"Request failed: {e}")
        return {"error": str(e)}


async def _patch(path: str, json_data: dict) -> dict | None:
    """Make a PATCH request to the API."""
    url = f"{API_URL}{path}"
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.patch(url, headers=_headers(), json=json_data)
            if resp.status_code == 401:
                return {"error": "Authentication failed. Check your API_KEY."}
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error(f"API error {e.response.status_code}: {e.response.text}")
        return {"error": f"API returned {e.response.status_code}"}
    except Exception as e:
        logger.error(f"Request failed: {e}")
        return {"error": str(e)}


async def _put(path: str, json_data: dict) -> dict | None:
    """Make a PUT request to the API."""
    url = f"{API_URL}{path}"
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.put(url, headers=_headers(), json=json_data)
            if resp.status_code == 401:
                return {"error": "Authentication failed. Check your API_KEY."}
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error(f"API error {e.response.status_code}: {e.response.text}")
        return {"error": f"API returned {e.response.status_code}"}
    except Exception as e:
        logger.error(f"Request failed: {e}")
        return {"error": str(e)}


async def _delete(path: str) -> dict | None:
    """Make a DELETE request to the API."""
    url = f"{API_URL}{path}"
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.delete(url, headers=_headers())
            if resp.status_code == 401:
                return {"error": "Authentication failed. Check your API_KEY."}
            resp.raise_for_status()
            if resp.status_code == 204:
                return {"success": True}
            return resp.json()
    except httpx.HTTPStatusError as e:
        logger.error(f"API error {e.response.status_code}: {e.response.text}")
        return {"error": f"API returned {e.response.status_code}"}
    except Exception as e:
        logger.error(f"Request failed: {e}")
        return {"error": str(e)}


async def _post_file(path: str, file_path: str) -> dict | None:
    """Upload a file via multipart POST to the API."""
    url = f"{API_URL}{path}"
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            with open(file_path, "rb") as f:
                files = {"file": (os.path.basename(file_path), f, "text/csv")}
                resp = await client.post(url, headers=_headers(), files=files)
            if resp.status_code == 401:
                return {"error": "Authentication failed. Check your API_KEY."}
            resp.raise_for_status()
            return resp.json()
    except FileNotFoundError:
        return {"error": f"File not found: {file_path}"}
    except httpx.HTTPStatusError as e:
        logger.error(f"API error {e.response.status_code}: {e.response.text}")
        return {"error": f"API returned {e.response.status_code}"}
    except Exception as e:
        logger.error(f"Request failed: {e}")
        return {"error": str(e)}


# ============================================
# Resources (read-only context for AI)
# ============================================


@mcp.resource("account://balances")
async def get_account_balances_resource() -> str:
    """Current balances for all linked bank accounts."""
    data = await _get("/transactions/summary/accounts")
    if not data:
        return "No account data available."
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    if not data:
        return "No linked bank accounts found."

    lines = ["# Account Balances\n"]
    total = 0.0
    for acc in data:
        name = acc.get("account_name", "Unknown")
        inst = acc.get("institution_name", "")
        bal = acc.get("current_balance") or 0
        avail = acc.get("available_balance")
        acc_type = acc.get("type", "")
        subtype = acc.get("subtype", "")
        total += bal

        line = f"- **{name}**"
        if inst:
            line += f" ({inst})"
        if acc_type:
            line += f" — {acc_type}/{subtype}"
        line += f"\n  Current: ${bal:,.2f}"
        if avail is not None:
            line += f" | Available: ${avail:,.2f}"
        lines.append(line)

    lines.append(f"\n**Total Balance: ${total:,.2f}**")
    return "\n".join(lines)


@mcp.resource("transactions://recent")
async def get_recent_transactions() -> str:
    """Last 50 transactions across all accounts."""
    data = await _get("/transactions", params={"limit": 50})
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    txns = data.get("transactions", []) if isinstance(data, dict) else []
    if not txns:
        return "No transactions found."

    lines = ["# Recent Transactions (last 50)\n"]
    for t in txns:
        name = t.get("merchant_name") or t.get("name") or "Unknown"
        acc_name = t.get("account_name", "")
        amount = t.get("amount", 0)
        sign = "-" if amount > 0 else "+"
        lines.append(
            f"- {t.get('date')} | {sign}${abs(amount):,.2f} | {name} | {acc_name}"
        )
    return "\n".join(lines)


@mcp.resource("bills://upcoming")
async def get_upcoming_bills() -> str:
    """Scheduled bills and income for the next 30 days."""
    data = await _get("/transactions/dashboard")
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    bills = data.get("upcoming_bills", []) if isinstance(data, dict) else []
    if not bills:
        return "No upcoming bills or income in the next 30 days."

    today = date.today()
    lines = ["# Upcoming Bills & Income (next 30 days)\n"]
    for bill in bills:
        due = bill.get("due_date", "")
        name = bill.get("name", "Unknown")
        amount = bill.get("expected_amount", 0)
        bill_type = bill.get("type", "expense")
        try:
            due_date = date.fromisoformat(due)
            days_until = (due_date - today).days
            lines.append(
                f"- {due} ({days_until}d) | ${amount:,.2f} | {name} | {bill_type}"
            )
        except (ValueError, TypeError):
            lines.append(f"- {due} | ${amount:,.2f} | {name} | {bill_type}")
    return "\n".join(lines)


# ============================================
# Tools (actions AI can invoke)
# ============================================


@mcp.tool()
async def list_accounts() -> str:
    """List all bank accounts (Plaid-connected and manual) with their account IDs, balances, and types."""
    lines = ["# All Accounts\n"]

    # Plaid accounts
    items = await _get("/plaid/items")
    if isinstance(items, list):
        for item in items:
            inst_name = item.get("nickname") or item.get("institution_name") or "Unknown"
            lines.append(f"## {inst_name} ({item.get('institution_name', '')})")
            for acc in item.get("accounts", []):
                name = acc.get("nickname") or acc.get("name") or "Unknown"
                official = acc.get("official_name") or ""
                acc_type = acc.get("type", "")
                subtype = acc.get("subtype", "")
                mask = acc.get("mask", "")
                bal = acc.get("current_balance")
                avail = acc.get("available_balance")
                account_id = acc.get("account_id", "")

                bal_str = f"${bal:,.2f}" if bal is not None else "N/A"
                avail_str = f" | available: ${avail:,.2f}" if avail is not None else ""
                mask_str = f" (...{mask})" if mask else ""
                official_str = f" — {official}" if official and official != name else ""

                lines.append(
                    f"- **{name}**{official_str}{mask_str} | {acc_type}/{subtype} | "
                    f"balance: {bal_str}{avail_str}\n"
                    f"  account_id: `{account_id}`"
                )
            lines.append("")

    # Manual accounts
    manual = await _get("/manual/institutions")
    if isinstance(manual, list) and manual:
        for inst in manual:
            inst_name = inst.get("name", "Unknown")
            lines.append(f"## {inst_name} (manual)")
            for acc in inst.get("accounts", []):
                name = acc.get("name", "Unknown")
                acc_type = acc.get("type", "")
                subtype = acc.get("subtype", "")
                bal = acc.get("current_balance")
                account_id = acc.get("account_id", acc.get("id", ""))

                bal_str = f"${bal:,.2f}" if bal is not None else "N/A"
                lines.append(
                    f"- **{name}** | {acc_type}/{subtype} | balance: {bal_str}\n"
                    f"  account_id: `{account_id}`"
                )
            lines.append("")

    if len(lines) == 1:
        return "No accounts found. Connect a bank via Plaid or create a manual institution."

    return "\n".join(lines)


@mcp.tool()
async def get_account_balances(
    institution: Optional[str] = None,
    account_name: Optional[str] = None,
    account_type: Optional[str] = None,
) -> str:
    """Get account balances with computed display values (what the dashboard shows) and net worth summary.

    Filters (all optional):
    - institution: partial match on institution name (e.g. "chase")
    - account_name: partial match on account name or nickname (e.g. "checking")
    - account_type: exact match — depository, credit, loan, or investment
    """
    params = {}
    if institution:
        params["institution"] = institution
    if account_name:
        params["account_name"] = account_name
    if account_type:
        params["account_type"] = account_type

    data = await _get("/plaid/accounts/balances", params=params or None)
    if not data or isinstance(data, dict) and "error" in data:
        return f"Error: {data.get('error', 'Unknown error')}" if data else "No response from API."

    accounts = data.get("accounts", [])
    summary = data.get("summary", {})

    if not accounts:
        filter_desc = []
        if institution:
            filter_desc.append(f"institution={institution}")
        if account_name:
            filter_desc.append(f"name={account_name}")
        if account_type:
            filter_desc.append(f"type={account_type}")
        hint = f" matching {', '.join(filter_desc)}" if filter_desc else ""
        return f"No accounts found{hint}."

    lines = ["# Account Balances\n"]
    for acc in accounts:
        name = acc.get("account_name", "Unknown")
        inst = acc.get("institution_name", "")
        atype = acc.get("account_type", "")
        subtype = acc.get("subtype", "")
        mask = acc.get("mask", "")
        display = acc.get("display_balance", 0)
        current = acc.get("current_balance")
        available = acc.get("available_balance")
        credit_limit = acc.get("credit_limit")

        mask_str = f" (...{mask})" if mask else ""
        inst_str = f" @ {inst}" if inst else ""
        lines.append(f"**{name}**{mask_str}{inst_str} — {atype}/{subtype}")
        lines.append(f"  Display balance: **${display:,.2f}**")

        details = []
        if current is not None:
            details.append(f"current: ${current:,.2f}")
        if available is not None:
            details.append(f"available: ${available:,.2f}")
        if credit_limit is not None:
            details.append(f"limit: ${credit_limit:,.2f}")
        if details:
            lines.append(f"  ({', '.join(details)})")
        lines.append("")

    lines.append("---")
    lines.append("## Summary")
    lines.append(f"- Total Assets: **${summary.get('total_assets', 0):,.2f}**")
    lines.append(f"- Total Liabilities: **${summary.get('total_liabilities', 0):,.2f}**")
    lines.append(f"- Net Worth: **${summary.get('net_worth', 0):,.2f}**")

    return "\n".join(lines)


async def _resolve_institution_accounts(institution: str) -> list[str]:
    """Look up account IDs by institution name (case-insensitive partial match)."""
    account_ids = []
    inst_lower = institution.lower()

    # Check Plaid items
    items = await _get("/plaid/items")
    if isinstance(items, list):
        for item in items:
            name = (item.get("institution_name") or item.get("nickname") or "").lower()
            if inst_lower in name:
                for acc in item.get("accounts", []):
                    if acc.get("account_id"):
                        account_ids.append(acc["account_id"])

    # Check manual institutions
    manual = await _get("/manual/institutions")
    if isinstance(manual, list):
        for inst in manual:
            name = (inst.get("name") or "").lower()
            if inst_lower in name:
                for acc in inst.get("accounts", []):
                    if acc.get("account_id"):
                        account_ids.append(acc["account_id"])

    return account_ids


@mcp.tool()
async def search_transactions(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    min_amount: Optional[float] = None,
    max_amount: Optional[float] = None,
    merchant: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    account_id: Optional[str] = None,
    institution: Optional[str] = None,
    limit: int = 20,
) -> str:
    """Search transactions with filters. Dates in YYYY-MM-DD format. Amounts are absolute values.
    Use institution to filter by bank name (e.g. 'Fidelity', 'Chase').
    Use account_id to filter by a specific account ID."""
    # Resolve institution name to account IDs
    resolved_ids = []
    if institution:
        resolved_ids = await _resolve_institution_accounts(institution)
        if not resolved_ids:
            return f"No accounts found for institution '{institution}'."

    params = {"limit": min(limit, 100)}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    if min_amount is not None:
        params["min_amount"] = min_amount
    if max_amount is not None:
        params["max_amount"] = max_amount
    if merchant:
        params["merchant"] = merchant
    if category:
        params["category"] = category
    if search:
        params["search"] = search
    if account_id:
        resolved_ids.append(account_id)
    if resolved_ids:
        params["account_ids"] = ",".join(resolved_ids)

    data = await _get("/transactions", params=params)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    txns = data.get("transactions", []) if isinstance(data, dict) else []
    total = data.get("total_count", len(txns)) if isinstance(data, dict) else len(txns)

    if not txns:
        return "No transactions found matching your criteria."

    lines = [f"Found {total} transaction(s) (showing {len(txns)}):\n"]
    for t in txns:
        name = t.get("merchant_name") or t.get("name") or "Unknown"
        amount = t.get("amount", 0)
        sign = "-" if amount > 0 else "+"
        primary_cat = t.get("primary_category")
        cats = primary_cat or ", ".join(t.get("category") or []) or "uncategorized"
        nickname = t.get('account_nickname') or ''
        official = t.get('account_official_name') or ''
        mask = t.get('account_mask') or ''
        inst = t.get('institution_name') or ''
        # Build rich account label: "Nickname (Official ...1234)" or fallback
        if nickname:
            acc_label = nickname
            if official or mask:
                detail = f"{official} ...{mask}" if official and mask else (official or f"...{mask}")
                acc_label = f"{nickname} ({detail})"
        else:
            acc_label = t.get('account_name') or ''
        acc_display = f"{inst} - {acc_label}" if inst else acc_label
        lines.append(f"- {t.get('date')} | {sign}${abs(amount):,.2f} | {name} | {acc_display} | {cats} (id: {t.get('id')})")
    return "\n".join(lines)


@mcp.tool()
async def categorize_transaction(
    transaction_id: str,
    category: str,
) -> str:
    """Set the category on a transaction.

    Args:
        transaction_id: UUID of the transaction to categorize
        category: Category name to assign (e.g. 'Salary', 'Groceries', 'Rent')
    """
    data = await _patch(
        f"/transactions/{transaction_id}",
        {"primary_category": category},
    )
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    name = data.get("merchant_name") or data.get("name") or "Unknown"
    amount = data.get("amount", 0)
    sign = "-" if amount > 0 else "+"
    return (
        f"Categorized **{name}** ({sign}${abs(amount):,.2f} on {data.get('date')}) "
        f"as **{data.get('primary_category')}**."
    )


@mcp.tool()
async def delete_transaction(
    transaction_id: str,
    confirm: bool = False,
) -> str:
    """Delete a downloaded transaction. Two-step: first call shows details, second call with confirm=true deletes.

    Args:
        transaction_id: UUID of the transaction to delete
        confirm: Set to true to actually delete. Default false shows transaction details first.
    """
    if not confirm:
        data = await _get(f"/transactions/{transaction_id}")
        if isinstance(data, dict) and "error" in data:
            return f"Error: {data['error']}"
        name = data.get("merchant_name") or data.get("name") or "Unknown"
        amount = data.get("amount", 0)
        sign = "-" if amount > 0 else "+"
        return (
            f"About to delete: **{name}** | {sign}${abs(amount):,.2f} | {data.get('date')} | "
            f"{data.get('account_name', 'Unknown account')}\n\n"
            f"Call again with confirm=true to delete transaction {transaction_id}."
        )

    data = await _delete(f"/transactions/{transaction_id}?confirm=true")
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    name = data.get("merchant_name") or data.get("name") or "Unknown"
    amount = data.get("amount", 0)
    sign = "-" if amount > 0 else "+"
    return f"Deleted transaction: **{name}** ({sign}${abs(amount):,.2f} on {data.get('date')})"


@mcp.tool()
async def analyze_spending(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    group_by: str = "category",
) -> str:
    """Analyze spending grouped by category or merchant. Dates in YYYY-MM-DD format."""
    if group_by not in ("category", "merchant"):
        return "Error: group_by must be 'category' or 'merchant'."

    if group_by == "category":
        params = {}
        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date

        data = await _get("/transactions/summary/categories", params=params)
        if isinstance(data, dict) and "error" in data:
            return f"Error: {data['error']}"

        if not data:
            return "No spending data found for the given period."

        lines = ["# Spending by Category\n"]
        for row in data:
            cat = row.get("category", "Unknown")
            total = row.get("total_amount", 0)
            count = row.get("transaction_count", 0)
            lines.append(f"- {cat}: ${total:,.2f} ({count} txn)")
        return "\n".join(lines)
    else:
        # For merchant grouping, fetch transactions and aggregate client-side
        params = {"limit": 500}
        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date

        data = await _get("/transactions", params=params)
        if isinstance(data, dict) and "error" in data:
            return f"Error: {data['error']}"

        txns = data.get("transactions", []) if isinstance(data, dict) else []
        if not txns:
            return "No spending data found for the given period."

        # Aggregate by merchant
        merchants: dict[str, dict] = {}
        for t in txns:
            name = t.get("merchant_name") or t.get("name") or "Unknown"
            amount = t.get("amount", 0)
            if name not in merchants:
                merchants[name] = {"total": 0, "count": 0}
            merchants[name]["total"] += amount
            merchants[name]["count"] += 1

        # Sort by total descending
        sorted_merchants = sorted(
            merchants.items(), key=lambda x: x[1]["total"], reverse=True
        )

        lines = ["# Spending by Merchant\n"]
        for name, stats in sorted_merchants[:25]:
            lines.append(f"- {name}: ${stats['total']:,.2f} ({stats['count']} txn)")
        return "\n".join(lines)


@mcp.tool()
async def mark_bill_paid(
    occurrence_id: str,
    paid_date: Optional[str] = None,
    actual_amount: Optional[float] = None,
) -> str:
    """Mark a scheduled bill occurrence as paid. occurrence_id is a UUID string."""
    json_data = {"status": "paid"}
    if paid_date:
        json_data["paid_date"] = paid_date
    if actual_amount is not None:
        json_data["actual_amount"] = actual_amount

    data = await _patch(f"/occurrences/{occurrence_id}", json_data)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    if data:
        return f"Marked occurrence {occurrence_id} as paid."
    return f"Failed to mark occurrence {occurrence_id} as paid."


@mcp.tool()
async def get_financial_summary() -> str:
    """Get a comprehensive financial summary: balances, monthly spending/income, upcoming bills."""
    data = await _get("/transactions/dashboard")
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    if not data:
        return "Could not retrieve financial summary."

    total_balance = data.get("total_balance", 0)
    total_accounts = data.get("total_accounts", 0)
    monthly_spending = data.get("monthly_spending", 0)
    monthly_income = data.get("monthly_income", 0)
    upcoming = data.get("upcoming_bills", [])

    today = date.today()
    lines = [
        "# Financial Summary\n",
        f"**Total Balance:** ${total_balance:,.2f} across {total_accounts} account(s)",
        f"**This Month:** ${monthly_spending:,.2f} spent | ${monthly_income:,.2f} income",
        "",
    ]

    if upcoming:
        lines.append("## Upcoming Bills (next 30 days)")
        for bill in upcoming:
            due = bill.get("due_date", "")
            name = bill.get("name", "Unknown")
            amount = bill.get("expected_amount", 0)
            try:
                due_date = date.fromisoformat(due)
                days = (due_date - today).days
                lines.append(f"- {due} ({days}d) | ${amount:,.2f} | {name}")
            except (ValueError, TypeError):
                lines.append(f"- {due} | ${amount:,.2f} | {name}")
    else:
        lines.append("No bills due in the next 30 days.")

    return "\n".join(lines)


@mcp.tool()
async def list_categories(type: Optional[str] = None) -> str:
    """List all transaction categories. Optionally filter by type: 'expense', 'income', or 'both'."""
    params = {}
    if type:
        params["type"] = type

    data = await _get("/categories", params=params)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    if not data:
        return "No categories found."

    lines = [f"Found {len(data)} category(ies):\n"]
    for cat in data:
        name = cat.get("name", "Unknown")
        cat_type = cat.get("type", "")
        color = cat.get("color", "")
        system = " (system)" if cat.get("is_system") else ""
        lines.append(f"- **{name}** | {cat_type} | {color}{system}")
    return "\n".join(lines)


@mcp.tool()
async def sync_transactions(item_id: Optional[str] = None) -> str:
    """Sync transactions from connected banks. Fetches new transactions from Plaid and saves them.

    If item_id is provided, syncs only that bank. Otherwise syncs all connected banks.
    """
    # Get list of connected banks
    items = await _get("/plaid/items")
    if isinstance(items, dict) and "error" in items:
        return f"Error: {items['error']}"
    if not items:
        return "No connected banks found. Connect a bank first."

    # Filter to specific item if requested
    if item_id:
        items = [i for i in items if i.get("item_id") == item_id]
        if not items:
            return f"No bank found with item_id: {item_id}"

    results = []
    for item in items:
        iid = item.get("item_id")
        bank_name = item.get("institution_name") or item.get("nickname") or "Unknown"

        # Step 1: Trigger Plaid to fetch fresh data from the bank
        refresh_resp = await _post(f"/plaid/items/{iid}/transactions/refresh")
        if isinstance(refresh_resp, dict) and refresh_resp.get("error"):
            results.append(
                f"- **{bank_name}**: Refresh failed — {refresh_resp['error']}"
            )
            continue

        # Step 2: Sync transactions to our database
        sync_resp = await _post("/plaid/transactions/sync", {"item_id": iid})
        if isinstance(sync_resp, dict) and sync_resp.get("error"):
            results.append(f"- **{bank_name}**: Sync failed — {sync_resp['error']}")
            continue

        if isinstance(sync_resp, dict):
            msg = sync_resp.get("message", "Synced.")
            added = sync_resp.get("added_count", 0)
            modified = sync_resp.get("modified_count", 0)
            removed = sync_resp.get("removed_count", 0)
            results.append(
                f"- **{bank_name}**: {msg} (added: {added}, modified: {modified}, removed: {removed})"
            )
        else:
            results.append(f"- **{bank_name}**: Synced.")

    return "# Transaction Sync Results\n\n" + "\n".join(results)


# ============================================
# Scheduled Transactions (Bills & Income)
# ============================================


@mcp.tool()
async def list_scheduled_transactions(
    type: Optional[str] = None,
    is_active: Optional[bool] = True,
    category_id: Optional[str] = None,
) -> str:
    """List all scheduled transactions (recurring bills and income).

    Args:
        type: Filter by type — 'expense' or 'income'. None returns both.
        is_active: Filter by active status. Defaults to True (only active).
        category_id: Filter by category UUID.
    """
    params = {"page_size": 100}
    if type:
        params["type"] = type
    if is_active is not None:
        params["is_active"] = str(is_active).lower()
    if category_id:
        params["category_id"] = category_id

    data = await _get("/scheduled-transactions", params=params)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    items = data.get("items", []) if isinstance(data, dict) else []
    total = data.get("total", len(items)) if isinstance(data, dict) else len(items)

    if not items:
        return "No scheduled transactions found."

    lines = [f"Found {total} scheduled transaction(s):\n"]
    for item in items:
        name = item.get("name", "Unknown")
        amount = item.get("amount", 0)
        txn_type = item.get("type", "")
        freq = item.get("frequency", "")
        active = item.get("is_active", True)
        cat = item.get("category", {})
        cat_name = cat.get("name", "") if cat else ""
        start = item.get("start_date", "")
        end = item.get("end_date", "")
        auto_pay = item.get("is_auto_pay", False)
        item_id = item.get("id", "")

        status = "" if active else " [INACTIVE]"
        cat_str = f" | {cat_name}" if cat_name else ""
        auto_str = " | auto-pay" if auto_pay else ""
        end_str = f" until {end}" if end else ""
        type_icon = "expense" if txn_type == "expense" else "income"

        lines.append(
            f"- **{name}** | ${float(amount):,.2f} | {type_icon} | {freq}{cat_str}"
            f"{auto_str} | starts {start}{end_str}{status} (id: {item_id})"
        )
    return "\n".join(lines)


@mcp.tool()
async def create_scheduled_transaction(
    name: str,
    amount: float,
    type: str,
    frequency: str,
    start_date: str,
    account_id: Optional[str] = None,
    category_id: Optional[str] = None,
    end_date: Optional[str] = None,
    day_of_month: Optional[int] = None,
    day_of_week: Optional[int] = None,
    custom_frequency_days: Optional[int] = None,
    is_auto_pay: bool = False,
    is_variable: bool = False,
    reminder_days: int = 3,
    notes: Optional[str] = None,
) -> str:
    """Create a scheduled recurring transaction (bill or income).

    Args:
        name: Name of the transaction (e.g., "Netflix", "Paycheck", "Rent")
        amount: Amount in dollars (always positive)
        type: Transaction type — 'expense' or 'income'
        frequency: How often — 'weekly', 'biweekly', 'monthly', 'quarterly', 'yearly', or 'custom'
        start_date: When it starts (YYYY-MM-DD)
        account_id: Optional Plaid account_id string to link this bill to a specific bank account
        category_id: Optional category UUID (use list_categories to find IDs)
        end_date: Optional end date (YYYY-MM-DD). Omit for indefinite.
        day_of_month: Day of month for monthly/quarterly (1-31). Defaults to start_date's day.
        day_of_week: Day of week for weekly/biweekly (0=Monday, 6=Sunday). Defaults to start_date's day.
        custom_frequency_days: Number of days between occurrences (required when frequency='custom')
        is_auto_pay: Whether this is on auto-pay
        is_variable: Whether the amount varies each period
        reminder_days: Days before due date to remind (0-30, default 3)
        notes: Optional notes
    """
    payload = {
        "name": name,
        "amount": amount,
        "type": type,
        "frequency": frequency,
        "start_date": start_date,
        "is_auto_pay": is_auto_pay,
        "is_variable": is_variable,
        "reminder_days": reminder_days,
    }
    if account_id:
        payload["plaid_account_id"] = account_id
    if category_id:
        payload["category_id"] = category_id
    if end_date:
        payload["end_date"] = end_date
    if day_of_month is not None:
        payload["day_of_month"] = day_of_month
    if day_of_week is not None:
        payload["day_of_week"] = day_of_week
    if custom_frequency_days is not None:
        payload["custom_frequency_days"] = custom_frequency_days
    if notes:
        payload["notes"] = notes

    data = await _post("/scheduled-transactions", payload)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    return (
        f"Created scheduled {data.get('type', type)}: **{data.get('name', name)}** "
        f"— ${float(data.get('amount', amount)):,.2f} {data.get('frequency', frequency)} "
        f"starting {data.get('start_date', start_date)} (id: {data.get('id')})"
    )


@mcp.tool()
async def update_scheduled_transaction(
    transaction_id: str,
    name: Optional[str] = None,
    amount: Optional[float] = None,
    type: Optional[str] = None,
    frequency: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    account_id: Optional[str] = None,
    category_id: Optional[str] = None,
    day_of_month: Optional[int] = None,
    day_of_week: Optional[int] = None,
    custom_frequency_days: Optional[int] = None,
    is_auto_pay: Optional[bool] = None,
    is_variable: Optional[bool] = None,
    is_active: Optional[bool] = None,
    reminder_days: Optional[int] = None,
    notes: Optional[str] = None,
) -> str:
    """Update a scheduled transaction. Only provided fields are changed.

    Args:
        transaction_id: UUID of the scheduled transaction to update
        name: New name
        amount: New amount (positive number)
        type: New type — 'expense' or 'income'
        frequency: New frequency — 'weekly', 'biweekly', 'monthly', 'quarterly', 'yearly', 'custom'
        start_date: New start date (YYYY-MM-DD)
        end_date: New end date (YYYY-MM-DD)
        account_id: Plaid account_id string to link to a bank account (or empty string to unlink)
        category_id: New category UUID
        day_of_month: New day of month (1-31)
        day_of_week: New day of week (0=Monday, 6=Sunday)
        custom_frequency_days: New custom interval in days
        is_auto_pay: Whether on auto-pay
        is_variable: Whether amount varies
        is_active: Activate or deactivate
        reminder_days: Days before due to remind (0-30)
        notes: Updated notes
    """
    payload = {}
    if name is not None:
        payload["name"] = name
    if amount is not None:
        payload["amount"] = amount
    if type is not None:
        payload["type"] = type
    if frequency is not None:
        payload["frequency"] = frequency
    if start_date is not None:
        payload["start_date"] = start_date
    if end_date is not None:
        payload["end_date"] = end_date
    if account_id is not None:
        payload["plaid_account_id"] = account_id if account_id else None
    if category_id is not None:
        payload["category_id"] = category_id
    if day_of_month is not None:
        payload["day_of_month"] = day_of_month
    if day_of_week is not None:
        payload["day_of_week"] = day_of_week
    if custom_frequency_days is not None:
        payload["custom_frequency_days"] = custom_frequency_days
    if is_auto_pay is not None:
        payload["is_auto_pay"] = is_auto_pay
    if is_variable is not None:
        payload["is_variable"] = is_variable
    if is_active is not None:
        payload["is_active"] = is_active
    if reminder_days is not None:
        payload["reminder_days"] = reminder_days
    if notes is not None:
        payload["notes"] = notes

    if not payload:
        return "No fields to update. Provide at least one field to change."

    data = await _put(f"/scheduled-transactions/{transaction_id}", payload)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    return (
        f"Updated **{data.get('name')}** — ${float(data.get('amount', 0)):,.2f} "
        f"{data.get('frequency')} ({data.get('type')}) (id: {data.get('id')})"
    )


@mcp.tool()
async def delete_scheduled_transaction(transaction_id: str) -> str:
    """Delete a scheduled transaction and all its occurrences.

    Args:
        transaction_id: UUID of the scheduled transaction to delete
    """
    data = await _delete(f"/scheduled-transactions/{transaction_id}")
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return f"Deleted scheduled transaction {transaction_id} and all its occurrences."


@mcp.tool()
async def list_upcoming_occurrences(
    days: int = 30,
    type: Optional[str] = None,
) -> str:
    """List upcoming bill and income occurrences for the next N days.

    Args:
        days: Number of days to look ahead (1-365, default 30)
        type: Filter by type — 'expense' or 'income'. None returns both.
    """
    params = {"days": min(days, 365)}
    if type:
        params["type"] = type

    data = await _get("/scheduled-transactions/upcoming", params=params)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    items = data.get("items", []) if isinstance(data, dict) else []
    if not items:
        return f"No upcoming occurrences in the next {days} day(s)."

    today = date.today()
    lines = [f"# Upcoming Occurrences (next {days} days) — {len(items)} item(s)\n"]

    total_expenses = 0.0
    total_income = 0.0

    for item in items:
        name = item.get("transaction_name", "Unknown")
        amount = float(item.get("expected_amount", 0))
        due = item.get("due_date", "")
        txn_type = item.get("transaction_type", "")
        freq = item.get("frequency", "")
        cat_name = item.get("category_name", "")
        auto_pay = item.get("is_auto_pay", False)
        days_until = item.get("days_until_due", "?")
        occ_id = item.get("id", "")

        if txn_type == "expense":
            total_expenses += amount
        else:
            total_income += amount

        cat_str = f" | {cat_name}" if cat_name else ""
        auto_str = " | auto-pay" if auto_pay else ""
        type_icon = "expense" if txn_type == "expense" else "income"

        lines.append(
            f"- {due} ({days_until}d) | **{name}** | ${amount:,.2f} | "
            f"{type_icon} | {freq}{cat_str}{auto_str} (occ_id: {occ_id})"
        )

    lines.append(f"\n**Total upcoming expenses:** ${total_expenses:,.2f}")
    lines.append(f"**Total upcoming income:** ${total_income:,.2f}")
    lines.append(f"**Net:** ${total_income - total_expenses:,.2f}")

    return "\n".join(lines)


# ============================================
# Occurrence Management (Skip / Match / Unlink)
# ============================================


@mcp.tool()
async def skip_occurrence(occurrence_id: str) -> str:
    """Skip a scheduled transaction occurrence without affecting the recurring schedule.

    Args:
        occurrence_id: UUID of the occurrence to skip
    """
    data = await _patch(f"/occurrences/{occurrence_id}", {"status": "skipped"})
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return f"Skipped occurrence {occurrence_id}."


@mcp.tool()
async def unskip_occurrence(occurrence_id: str) -> str:
    """Revert a skipped occurrence back to pending status.

    Args:
        occurrence_id: UUID of the occurrence to unskip
    """
    data = await _patch(f"/occurrences/{occurrence_id}", {"status": "pending"})
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return f"Unskipped occurrence {occurrence_id} — now pending."


@mcp.tool()
async def match_transaction(occurrence_id: str, plaid_transaction_id: str) -> str:
    """Link a Plaid transaction to a scheduled occurrence, marking it as paid.

    Args:
        occurrence_id: UUID of the occurrence to match
        plaid_transaction_id: UUID of the Plaid transaction to link
    """
    data = await _post(
        f"/occurrences/{occurrence_id}/link",
        {"plaid_transaction_id": plaid_transaction_id},
    )
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return f"Matched occurrence {occurrence_id} to transaction {plaid_transaction_id}."


@mcp.tool()
async def unmatch_transaction(occurrence_id: str) -> str:
    """Unlink a matched occurrence, reverting it back to pending.

    Args:
        occurrence_id: UUID of the occurrence to unlink
    """
    data = await _post(f"/occurrences/{occurrence_id}/unlink")
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return f"Unlinked occurrence {occurrence_id} — reverted to pending."


# ============================================
# Manual Institutions & Accounts
# ============================================


@mcp.tool()
async def list_manual_institutions() -> str:
    """List all manual institutions (banks not connected via Plaid) and their accounts."""
    data = await _get("/manual/institutions")
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    if not data:
        return "No manual institutions found. Use create_manual_institution to add one."

    lines = [f"Found {len(data)} manual institution(s):\n"]
    for inst in data:
        name = inst.get("name", "Unknown")
        inst_id = inst.get("id", "")
        accounts = inst.get("accounts", [])
        lines.append(f"- **{name}** (id: {inst_id})")
        if accounts:
            for acc in accounts:
                acc_name = acc.get("name", "Unknown")
                acc_type = acc.get("type", "")
                subtype = acc.get("subtype", "")
                balance = acc.get("current_balance")
                bal_str = f" — ${balance:,.2f}" if balance is not None else ""
                type_str = f" ({acc_type}/{subtype})" if acc_type else ""
                acc_id = acc.get("account_id", acc.get("id", ""))
                lines.append(f"  - {acc_name}{type_str}{bal_str} (account_id: {acc_id})")
        else:
            lines.append("  - No accounts yet")
    return "\n".join(lines)


@mcp.tool()
async def create_manual_institution(name: str) -> str:
    """Create a manual institution for a bank that Plaid doesn't support.

    Args:
        name: The name of the bank or credit union (e.g., "Navy Federal", "Local Credit Union")
    """
    data = await _post("/manual/institutions", {"name": name})
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return f"Created institution **{data.get('name')}** (id: {data.get('id')})"


@mcp.tool()
async def rename_manual_institution(institution_id: str, new_name: str) -> str:
    """Rename a manual institution.

    Args:
        institution_id: The UUID of the institution to rename
        new_name: The new name for the institution
    """
    data = await _put(f"/manual/institutions/{institution_id}", {"name": new_name})
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return f"Renamed institution to **{data.get('name')}**"


@mcp.tool()
async def delete_manual_institution(institution_id: str) -> str:
    """Delete a manual institution and all its accounts and transactions.

    Args:
        institution_id: The UUID of the institution to delete
    """
    data = await _delete(f"/manual/institutions/{institution_id}")
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return f"Deleted institution {institution_id} and all associated accounts/transactions."


@mcp.tool()
async def create_manual_account(
    institution_id: str,
    name: str,
    type: str = "depository",
    subtype: Optional[str] = None,
    current_balance: Optional[float] = None,
) -> str:
    """Create a manual account under a manual institution.

    Args:
        institution_id: The UUID of the institution to add the account to
        name: Account name (e.g., "Checking", "Visa Card")
        type: Account type — depository, credit, loan, or investment
        subtype: Optional subtype (e.g., checking, savings, credit card, mortgage)
        current_balance: Optional starting balance
    """
    payload = {"name": name, "type": type}
    if subtype:
        payload["subtype"] = subtype
    if current_balance is not None:
        payload["current_balance"] = current_balance

    data = await _post(f"/manual/institutions/{institution_id}/accounts", payload)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return (
        f"Created account **{data.get('name')}** ({data.get('type')}) "
        f"under {data.get('institution_name')} (id: {data.get('id')})"
    )


@mcp.tool()
async def delete_manual_account(account_id: str) -> str:
    """Delete a manual account and all its transactions.

    Args:
        account_id: The UUID of the account to delete
    """
    data = await _delete(f"/manual/accounts/{account_id}")
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return f"Deleted account {account_id} and all associated transactions."


@mcp.tool()
async def import_csv_preview(account_id: str, csv_file_path: str) -> str:
    """Upload a CSV file and preview detected columns before importing.

    Returns the detected headers, sample rows, and suggested column mapping.
    Use the upload_id from the response with import_csv_confirm to complete the import.

    Args:
        account_id: The UUID of the manual account to import into
        csv_file_path: Absolute path to the CSV file on disk
    """
    data = await _post_file(f"/manual/accounts/{account_id}/import/preview", csv_file_path)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    headers = data.get("headers", [])
    sample = data.get("sample_rows", [])
    mapping = data.get("suggested_mapping", {})
    total = data.get("total_rows", 0)
    upload_id = data.get("upload_id", "")

    lines = [
        f"# CSV Preview — {total} rows detected\n",
        f"**Upload ID:** `{upload_id}` (use this with import_csv_confirm)\n",
        "## Headers & Suggested Mapping",
    ]
    for i, h in enumerate(headers):
        mapped_to = [k for k, v in mapping.items() if v == i]
        tag = f" ← **{mapped_to[0]}**" if mapped_to else ""
        lines.append(f"  {i}: {h}{tag}")

    lines.append("\n## Sample Rows")
    for row in sample[:3]:
        lines.append(f"  | {' | '.join(row)} |")

    return "\n".join(lines)


@mcp.tool()
async def import_csv_confirm(
    account_id: str,
    upload_id: str,
    date_column: int,
    description_column: int,
    amount_column: int,
    category_column: Optional[int] = None,
    date_format: str = "auto",
    amount_sign: str = "negative_is_expense",
) -> str:
    """Confirm and import transactions from a previously previewed CSV.

    Args:
        account_id: The UUID of the manual account to import into
        upload_id: The upload_id returned by import_csv_preview
        date_column: Column index for the date field
        description_column: Column index for the description/name field
        amount_column: Column index for the amount field
        category_column: Optional column index for category
        date_format: Date format — auto, MM/DD/YYYY, DD/MM/YYYY, or YYYY-MM-DD
        amount_sign: How to interpret amounts — negative_is_expense or positive_is_expense
    """
    payload = {
        "upload_id": upload_id,
        "column_mapping": {
            "date": date_column,
            "description": description_column,
            "amount": amount_column,
        },
        "date_format": date_format,
        "amount_sign": amount_sign,
    }
    if category_column is not None:
        payload["column_mapping"]["category"] = category_column

    data = await _post(f"/manual/accounts/{account_id}/import/confirm", payload)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    imported = data.get("imported_count", 0)
    skipped = data.get("skipped_count", 0)
    return f"Imported {imported} transaction(s). {skipped} row(s) skipped."


# ============================================
# Account Transaction Log (PDR-002)
# ============================================


@mcp.tool()
async def get_account_transactions(
    account_id: str,
    page: int = 1,
    page_size: int = 25,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    category: Optional[str] = None,
    amount_min: Optional[float] = None,
    amount_max: Optional[float] = None,
    search: Optional[str] = None,
) -> str:
    """Get paginated, filtered transactions for a specific account.

    Args:
        account_id: The Plaid account_id (from list_accounts).
        page: Page number (1-indexed, default 1).
        page_size: Results per page (1-100, default 25).
        date_from: Start date filter in YYYY-MM-DD format.
        date_to: End date filter in YYYY-MM-DD format.
        category: Comma-separated category names to filter by.
        amount_min: Minimum transaction amount.
        amount_max: Maximum transaction amount.
        search: Free-text search on merchant name or transaction name.

    Returns:
        Account info, pagination, spend/income summary, and transaction list with notes.
    """
    params = {"page": page, "pageSize": page_size}
    if date_from:
        params["dateFrom"] = date_from
    if date_to:
        params["dateTo"] = date_to
    if category:
        params["category"] = category
    if amount_min is not None:
        params["amountMin"] = amount_min
    if amount_max is not None:
        params["amountMax"] = amount_max
    if search:
        params["search"] = search

    data = await _get(f"/accounts/{account_id}/transactions", params=params)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    if not data:
        return "No data returned."

    acct = data.get("account", {})
    pagination = data.get("pagination", {})
    summary = data.get("summary", {})
    transactions = data.get("transactions", [])

    lines = [
        f"# {acct.get('name', 'Account')} — Transactions\n",
        f"**Balance:** ${acct.get('balance', 0):,.2f} | **Type:** {acct.get('type', '')} | **Institution:** {acct.get('institution_name', '')}",
        f"**Page {pagination.get('page', 1)} of {pagination.get('totalPages', 1)}** ({pagination.get('totalCount', 0)} total)\n",
        f"**Spend:** ${summary.get('totalSpend', 0):,.2f} | **Income:** ${summary.get('totalIncome', 0):,.2f} | **Net:** ${summary.get('net', 0):,.2f}\n",
    ]

    for t in transactions:
        txn_date = t.get("date", "")
        merchant = t.get("merchant_name") or t.get("name", "Unknown")
        amount = float(t.get("amount", 0))
        cat = t.get("primary_category", "")
        note = t.get("note", "")
        pending = " [PENDING]" if t.get("pending") else ""
        cat_str = f" | {cat}" if cat else ""
        note_str = f" | note: {note}" if note else ""
        lines.append(f"- {txn_date} | **{merchant}** | ${amount:,.2f}{cat_str}{pending}{note_str}")

    return "\n".join(lines)


@mcp.tool()
async def upsert_transaction_note(
    transaction_id: str,
    note: str,
) -> str:
    """Add or update a note on a transaction.

    Notes are stored separately and survive Plaid re-syncs.

    Args:
        transaction_id: The Plaid transaction_id (NOT the UUID).
        note: Note text (up to 500 characters).

    Returns:
        Confirmation that the note was saved.
    """
    data = await _put(f"/transactions/{transaction_id}/note", {"note_text": note})
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return f"Note saved on transaction {transaction_id}."


@mcp.tool()
async def delete_transaction_note(transaction_id: str) -> str:
    """Remove a note from a transaction.

    Args:
        transaction_id: The Plaid transaction_id (NOT the UUID).

    Returns:
        Confirmation that the note was removed.
    """
    data = await _delete(f"/transactions/{transaction_id}/note")
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return f"Note removed from transaction {transaction_id}."


# ============================================
# Budget Management (CLEARFI-021)
# ============================================


@mcp.tool()
async def list_budgets(
    budget_type: Optional[str] = None,
    year: Optional[int] = None,
) -> str:
    """List all budgets for the household.

    Args:
        budget_type: Filter by type — "annual", "monthly", "account", or "special". Omit for all.
        year: Filter budgets overlapping this year (e.g. 2026).

    Returns:
        List of budgets with type, period, limit, and ID.
    """
    params = {}
    if budget_type:
        params["budget_type"] = budget_type
    if year:
        params["year"] = year

    data = await _get("/budgets", params=params)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    if not data:
        return "No budgets found. Use create_budget to create one."

    lines = [f"Found {len(data)} budget(s):\n"]
    for b in data:
        name = b.get("name", "Unknown")
        btype = b.get("budget_type", "")
        start = b.get("period_start", "")
        end = b.get("period_end", "")
        limit = b.get("total_limit")
        limit_str = f"${limit:,.2f}" if limit is not None else "no limit"
        bid = b.get("id", "")
        parent = f" (parent: {b.get('parent_id')})" if b.get("parent_id") else ""
        lines.append(f"- **{name}** | {btype} | {start} to {end} | {limit_str}{parent} (id: {bid})")
    return "\n".join(lines)


@mcp.tool()
async def create_budget(
    name: str,
    budget_type: str,
    period_start: str,
    period_end: str,
    total_limit: Optional[float] = None,
    matching_mode: str = "loose",
    parent_id: Optional[str] = None,
    account_ids: Optional[str] = None,
) -> str:
    """Create a new budget.

    Budget types:
    - "annual": Top-level yearly budget with a hard spending cap
    - "monthly": Monthly budget, optionally under an annual parent
    - "account": Budget for a specific bank account (loose matching)
    - "special": Event/trip budget with custom date range

    Args:
        name: Budget name (e.g. "2026 Family Spending", "March 2026", "Basketball Trip").
        budget_type: One of "annual", "monthly", "account", "special".
        period_start: Start date in YYYY-MM-DD format.
        period_end: End date in YYYY-MM-DD format.
        total_limit: Optional spending cap in dollars. Omit for tracking-only.
        matching_mode: How transactions match — "loose", "category", "manual", or "mixed" (default "loose").
        parent_id: Optional UUID of parent budget (e.g. annual budget for a monthly child).
        account_ids: Optional comma-separated Plaid account_ids to link to this budget.

    Returns:
        The created budget with its ID.
    """
    payload = {
        "name": name,
        "budget_type": budget_type,
        "period_start": period_start,
        "period_end": period_end,
        "matching_mode": matching_mode,
    }
    if total_limit is not None:
        payload["total_limit"] = total_limit
    if parent_id:
        payload["parent_id"] = parent_id
    if account_ids:
        payload["account_ids"] = [a.strip() for a in account_ids.split(",") if a.strip()]

    data = await _post("/budgets", payload)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    limit_str = f"${data.get('total_limit', 0):,.2f}" if data.get("total_limit") else "no limit"
    return (
        f"Created **{data.get('name')}** ({data.get('budget_type')}) "
        f"| {data.get('period_start')} to {data.get('period_end')} "
        f"| {limit_str} (id: {data.get('id')})"
    )


@mcp.tool()
async def get_budget_status(budget_id: str) -> str:
    """Get live spend vs plan for a budget.

    Shows total spent, remaining, percentage used, per-line-item breakdown,
    and uncategorized spending bucket.

    Args:
        budget_id: UUID of the budget.

    Returns:
        Budget status with spend breakdown by line item and uncategorized bucket.
    """
    data = await _get(f"/budgets/{budget_id}/status")
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    if not data:
        return "Could not retrieve budget status."

    name = data.get("name", "Budget")
    start = data.get("period_start", "")
    end = data.get("period_end", "")
    limit = data.get("total_limit")
    spent = data.get("total_spent", 0)
    remaining = data.get("total_remaining")
    pct = data.get("pct_used")

    lines = [f"# {name} — Budget Status\n"]
    lines.append(f"**Period:** {start} to {end}")

    if limit is not None:
        lines.append(f"**Limit:** ${limit:,.2f} | **Spent:** ${spent:,.2f} | **Remaining:** ${remaining:,.2f} | **{pct:.1f}% used**")
    else:
        lines.append(f"**Spent:** ${spent:,.2f} (no limit set)")

    line_items = data.get("line_items", [])
    if line_items:
        lines.append("\n## Line Items")
        for li in line_items:
            label = li.get("label", "")
            planned = li.get("planned_amount", 0)
            actual = li.get("actual_amount", 0)
            li_remaining = li.get("remaining", 0)
            li_pct = li.get("pct_used", 0)
            count = li.get("transaction_count", 0)
            cat = li.get("category_name", "")
            cat_str = f" ({cat})" if cat else ""

            # Color indicator
            if li_pct > 100:
                indicator = "OVER"
            elif li_pct > 90:
                indicator = "HIGH"
            elif li_pct > 75:
                indicator = "WARN"
            else:
                indicator = "OK"

            lines.append(
                f"- **{label}**{cat_str} | ${actual:,.2f} / ${planned:,.2f} "
                f"({li_pct:.1f}%) [{indicator}] | {count} txn(s) | ${li_remaining:,.2f} left"
            )

    uncat_spent = data.get("uncategorized_spent", 0)
    uncat_count = data.get("uncategorized_count", 0)
    if uncat_spent > 0 or uncat_count > 0:
        lines.append(f"\n**Uncategorized:** ${uncat_spent:,.2f} across {uncat_count} transaction(s) — review recommended")

    return "\n".join(lines)


@mcp.tool()
async def update_budget(
    budget_id: str,
    name: Optional[str] = None,
    period_start: Optional[str] = None,
    period_end: Optional[str] = None,
    total_limit: Optional[float] = None,
    matching_mode: Optional[str] = None,
    account_ids: Optional[str] = None,
) -> str:
    """Update an existing budget. Only provided fields are changed.

    Args:
        budget_id: UUID of the budget to update.
        name: New name.
        period_start: New start date in YYYY-MM-DD format.
        period_end: New end date in YYYY-MM-DD format.
        total_limit: New spending limit.
        matching_mode: New matching mode — "loose", "category", "manual", or "mixed".
        account_ids: Comma-separated account_ids to replace linked accounts.

    Returns:
        The updated budget details.
    """
    payload = {}
    if name is not None:
        payload["name"] = name
    if period_start is not None:
        payload["period_start"] = period_start
    if period_end is not None:
        payload["period_end"] = period_end
    if total_limit is not None:
        payload["total_limit"] = total_limit
    if matching_mode is not None:
        payload["matching_mode"] = matching_mode
    if account_ids is not None:
        payload["account_ids"] = [a.strip() for a in account_ids.split(",") if a.strip()]

    if not payload:
        return "No fields to update."

    data = await _put(f"/budgets/{budget_id}", payload)
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"

    return f"Updated budget **{data.get('name')}** (id: {data.get('id')})"


@mcp.tool()
async def delete_budget(budget_id: str) -> str:
    """Delete a budget and all its line items and assignments.

    This is permanent — the budget, its line items, and all transaction assignments are removed.

    Args:
        budget_id: UUID of the budget to delete.

    Returns:
        Confirmation of deletion.
    """
    data = await _delete(f"/budgets/{budget_id}")
    if isinstance(data, dict) and "error" in data:
        return f"Error: {data['error']}"
    return f"Deleted budget {budget_id} and all associated data."


# ============================================
# Entry point
# ============================================

if __name__ == "__main__":
    if not API_KEY:
        logger.error("API_KEY environment variable is required")
        logger.error("Usage: API_URL=https://clearfi.thehandle.app/api API_KEY=gcal_... python mcp_server.py")
        sys.exit(1)

    logger.info(f"Connecting to API at {API_URL}")
    logger.info("Starting MCP server in stdio mode")
    mcp.run(transport="stdio")
