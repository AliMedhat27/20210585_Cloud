const API_BASE = ""; // same FastAPI server
const TOKEN_KEY = "warehouseApiToken";
const USER_KEY = "warehouseApiUser";

let inventoryData = [];
let ordersData = [];
let sessionUser = null;
let editingItemId = null;
let editingOldQty = 0;

const sessionBadge = document.getElementById("sessionBadge");
const alertContainer = document.getElementById("alertContainer");
const authAlert = document.getElementById("authAlert");
const authSection = document.getElementById("authSection");
const appSection = document.getElementById("appSection");
const logoutBtn = document.getElementById("logoutBtn");
const loginForm = document.getElementById("loginPageForm");
const signupForm = document.getElementById("signupPageForm");
const showLoginBtn = document.getElementById("showLoginBtn");
const showSignupBtn = document.getElementById("showSignupBtn");

function getToken() {
    return localStorage.getItem(TOKEN_KEY);
}

function authHeaders() {
    const token = getToken();
    return token ? { Authorization: `Bearer ${token}` } : {};
}

async function apiRequest(path, options = {}) {
    const headers = {
        "Content-Type": "application/json",
        ...authHeaders(),
        ...(options.headers || {}),
    };

    const response = await fetch(`${API_BASE}${path}`, { ...options, headers });

    if (response.status === 204) return null;

    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        const msg = data.detail || data.message || "Request failed";
        throw new Error(Array.isArray(msg) ? msg.map(e => e.msg).join(" | ") : msg);
    }
    return data;
}

function showAlert(message, type = "info") {
    alertContainer.innerHTML = `<div class="alert alert-${type} alert-dismissible fade show" role="alert">${message}<button type="button" class="btn-close" data-bs-dismiss="alert"></button></div>`;
}

function showAuthAlert(message, type = "danger") {
    authAlert.innerHTML = `<div class="alert alert-${type}" role="alert">${message}</div>`;
}

function clearAuthAlert() {
    authAlert.innerHTML = "";
}

function statusClass(status) {
    return status.toLowerCase().replaceAll(" ", "-");
}

function statusForQuantity(qty, threshold = 20) {
    if (qty === 0) return "Out of Stock";
    if (qty <= threshold) return "Low Stock";
    return "In Stock";
}

function showLoginView() {
    clearAuthAlert();
    loginForm.classList.remove("d-none");
    signupForm.classList.add("d-none");
    showLoginBtn.className = "btn btn-primary btn-sm";
    showSignupBtn.className = "btn btn-outline-primary btn-sm";
}

function showSignupView() {
    clearAuthAlert();
    signupForm.classList.remove("d-none");
    loginForm.classList.add("d-none");
    showSignupBtn.className = "btn btn-primary btn-sm";
    showLoginBtn.className = "btn btn-outline-primary btn-sm";
}

function showApp() {
    authSection.classList.add("d-none");
    appSection.classList.remove("d-none");
    logoutBtn.classList.remove("d-none");
}

function showAuth() {
    authSection.classList.remove("d-none");
    appSection.classList.add("d-none");
    logoutBtn.classList.add("d-none");
    sessionBadge.textContent = "Not Logged In";
}

function normalizeRole(role) {
    if (role === "coordinator" || role === "viewer") return "staff";
    return role || "staff";
}

function normalizeEmail(value) {
    const trimmed = value.trim();
    return trimmed.includes("@") ? trimmed : `${trimmed}@warehouse.com`;
}

function renderInventory() {
    const tbody = document.querySelector("#inventoryTable tbody");
    tbody.innerHTML = "";

    inventoryData.forEach((item) => {
        const status = statusForQuantity(item.quantity, item.low_stock_threshold);
        const row = document.createElement("tr");
        row.innerHTML = `
            <td>${item.sku}</td>
            <td>${item.name}</td>
            <td>${item.quantity}</td>
            <td><span class="status-pill ${statusClass(status)}">${status}</span></td>
            <td class="text-end">
                <button class="btn btn-sm btn-outline-primary me-1" data-action="edit" data-id="${item.id}">Edit</button>
                <button class="btn btn-sm btn-outline-danger" data-action="delete" data-id="${item.id}">Delete</button>
            </td>
        `;
        tbody.appendChild(row);
    });
}

function renderOrders() {
    const ordersList = document.getElementById("ordersList");
    ordersList.innerHTML = "";
    if (ordersData.length === 0) {
        ordersList.innerHTML = '<li class="list-group-item text-secondary">No orders yet.</li>';
        return;
    }

    ordersData.slice(0, 6).forEach((order) => {
        const item = document.createElement("li");
        item.className = "list-group-item";
        const firstItem = order.items && order.items[0] ? order.items[0] : null;
        item.textContent = `${order.reference_number} | ${order.order_type.toUpperCase()} | ${firstItem ? "Item #" + firstItem.item_id + " x " + firstItem.quantity : "No items"} | ${order.status}`;
        ordersList.appendChild(item);
    });
}

async function updateKpis() {
    const totalUnits = inventoryData.reduce((sum, item) => sum + item.quantity, 0);
    const lowStock = inventoryData.filter((item) => item.quantity <= item.low_stock_threshold).length;

    document.getElementById("kpiSkus").textContent = inventoryData.length;
    document.getElementById("kpiUnits").textContent = totalUnits;
    document.getElementById("kpiLowStock").textContent = lowStock;
    document.getElementById("kpiOrders").textContent = ordersData.length;
}

async function refreshData() {
    inventoryData = await apiRequest("/api/inventory");
    ordersData = await apiRequest("/api/orders");
    renderInventory();
    renderOrders();
    updateKpis();
}

async function login(email, password) {
    const data = await apiRequest("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
    });
    localStorage.setItem(TOKEN_KEY, data.access_token);
    localStorage.setItem(USER_KEY, JSON.stringify(data.user));
    sessionUser = data.user;
    sessionBadge.textContent = `${sessionUser.full_name} (${sessionUser.role})`;
    showApp();
    await refreshData();
}

loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearAuthAlert();
    const email = normalizeEmail(document.getElementById("loginUsername").value);
    const password = document.getElementById("loginPassword").value;

    try {
        await login(email, password);
    } catch (error) {
        showAuthAlert(error.message);
    }
});

signupForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearAuthAlert();

    const username = document.getElementById("signupUsername").value.trim();
    const password = document.getElementById("signupPassword").value;
    const confirmPassword = document.getElementById("signupConfirmPassword").value;
    const role = normalizeRole(document.getElementById("signupRole").value);

    if (password !== confirmPassword) {
        showAuthAlert("Passwords do not match.");
        return;
    }

    try {
        const email = normalizeEmail(username);
        await apiRequest("/api/auth/register", {
            method: "POST",
            body: JSON.stringify({
                full_name: username,
                email,
                password,
                role,
            }),
        });
        showAuthAlert("Account created. You can login now.", "success");
        showLoginView();
    } catch (error) {
        showAuthAlert(error.message);
    }
});

logoutBtn.addEventListener("click", () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    sessionUser = null;
    showAuth();
});

showLoginBtn.addEventListener("click", showLoginView);
showSignupBtn.addEventListener("click", showSignupView);

document.getElementById("inventoryForm").addEventListener("submit", async (event) => {
    event.preventDefault();

    const sku = document.getElementById("sku").value.trim();
    const name = document.getElementById("itemName").value.trim();
    const quantity = Number(document.getElementById("qty").value);

    try {
        if (editingItemId) {
            await apiRequest(`/api/inventory/${editingItemId}`, {
                method: "PUT",
                body: JSON.stringify({ name }),
            });
            const diff = quantity - editingOldQty;
            if (diff !== 0) {
                await apiRequest(`/api/inventory/${editingItemId}/adjust-stock`, {
                    method: "POST",
                    body: JSON.stringify({ change_amount: diff, reason: "Frontend edit quantity" }),
                });
            }
            showAlert("Item updated successfully.", "success");
        } else {
            await apiRequest("/api/inventory", {
                method: "POST",
                body: JSON.stringify({
                    sku,
                    name,
                    description: "Created from frontend",
                    category: "General",
                    quantity,
                    unit_price: 0,
                    warehouse_location: "A-01",
                    low_stock_threshold: 20,
                }),
            });
            showAlert("Item created successfully.", "success");
        }

        event.target.reset();
        editingItemId = null;
        editingOldQty = 0;
        document.getElementById("sku").disabled = false;
        document.getElementById("saveInventoryBtn").textContent = "Save";
        await refreshData();
    } catch (error) {
        showAlert(error.message, "danger");
    }
});

document.querySelector("#inventoryTable tbody").addEventListener("click", async (event) => {
    const button = event.target.closest("button");
    if (!button) return;

    const id = Number(button.dataset.id);
    const action = button.dataset.action;
    const item = inventoryData.find((x) => x.id === id);
    if (!item) return;

    if (action === "edit") {
        editingItemId = item.id;
        editingOldQty = item.quantity;
        document.getElementById("sku").value = item.sku;
        document.getElementById("sku").disabled = true;
        document.getElementById("itemName").value = item.name;
        document.getElementById("qty").value = item.quantity;
        document.getElementById("saveInventoryBtn").textContent = "Update";
    }

    if (action === "delete") {
        if (!confirm(`Delete ${item.name}? Admin only can delete.`)) return;
        try {
            await apiRequest(`/api/inventory/${id}`, { method: "DELETE" });
            showAlert("Item deleted successfully.", "success");
            await refreshData();
        } catch (error) {
            showAlert(error.message, "danger");
        }
    }
});

document.getElementById("orderForm").addEventListener("submit", async (event) => {
    event.preventDefault();

    const sku = document.getElementById("orderSku").value.trim();
    const quantity = Number(document.getElementById("orderQty").value);
    const orderType = document.getElementById("orderType").value;
    const item = inventoryData.find((x) => x.sku.toLowerCase() === sku.toLowerCase());

    if (!item) {
        showAlert("SKU not found in inventory.", "danger");
        return;
    }

    try {
        const order = await apiRequest("/api/orders", {
            method: "POST",
            body: JSON.stringify({
                order_type: orderType,
                supplier_or_customer: "Frontend Demo",
                notes: document.getElementById("orderId").value,
                items: [{ item_id: item.id, quantity, unit_price: item.unit_price || 0 }],
            }),
        });

        await apiRequest(`/api/orders/${order.id}/status`, {
            method: "PATCH",
            body: JSON.stringify({ status: "completed" }),
        });

        showAlert("Order processed and stock updated.", "success");
        event.target.reset();
        await refreshData();
    } catch (error) {
        showAlert(error.message, "danger");
    }
});

async function initializeApp() {
    logoutBtn.classList.add("d-none");
    const token = getToken();
    const savedUser = localStorage.getItem(USER_KEY);

    if (!token || !savedUser) {
        showAuth();
        return;
    }

    try {
        sessionUser = JSON.parse(savedUser);
        const me = await apiRequest("/api/auth/me");
        sessionUser = me;
        sessionBadge.textContent = `${sessionUser.full_name} (${sessionUser.role})`;
        showApp();
        await refreshData();
    } catch (_error) {
        localStorage.removeItem(TOKEN_KEY);
        localStorage.removeItem(USER_KEY);
        showAuth();
    }
}

initializeApp();
