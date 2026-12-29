const state = {
  menu: [],
  posMenu: [],
  tables: [],
  staff: [],
  offers: [],
  settings: {},
  activeBill: null,
  selectedType: "ALL",
  selectedCategory: "ALL",
  kbIndex: 0,
};

const $ = (id) => document.getElementById(id);

function toast(msg) {
  const el = $("toast");
  el.textContent = msg;
  el.style.display = "block";
  clearTimeout(toast._t);
  toast._t = setTimeout(() => (el.style.display = "none"), 2600);
}

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Request failed");
  }
  return res.json();
}

function money(val) {
  const cur = state.settings.currency || "₹";
  return `${cur}${Number(val || 0).toFixed(2)}`;
}

// ---------------------------------------------------------------------------
// Init & Navigation
// ---------------------------------------------------------------------------
async function initApp() {
  const today = new Date().toISOString().slice(0, 10);
  $("reportDateInput").value = today;
  $("reportMonthInput").value = today.slice(0, 7);

  setupNavigation();
  setupPosEvents();
  setupManagementEvents();

  await Promise.all([loadSettings(), loadStaff(), loadTables(), loadOffers(), loadMenu()]);
  await loadDailyReport();
  await loadMonthlyReport();
  await loadPurchases();
}

function setupNavigation() {
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-view").forEach((v) => v.classList.remove("active"));
      btn.classList.add("active");
      const tab = btn.dataset.tab;
      $(`tab-${tab}`).classList.add("active");

      if (tab === "reports") {
        await loadDailyReport();
        await loadMonthlyReport();
      } else if (tab === "inventory") {
        await loadPurchases();
      } else if (tab === "staff") {
        await loadStaff();
        await loadTables();
      }
    });
  });

  $("btnBackup").addEventListener("click", async () => {
    const res = await api("/api/backup", { method: "POST" });
    toast(`Backup saved: ${res.backup_path.split("\\").pop()}`);
  });
}

// ---------------------------------------------------------------------------
// Data Loaders
// ---------------------------------------------------------------------------
async function loadSettings() {
  state.settings = await api("/api/settings");
  $("brandName").textContent = state.settings.restaurant_name || "CopperBar POS";
  $("setRestName").value = state.settings.restaurant_name || "";
  $("setAddress").value = state.settings.address || "";
  $("setPhone").value = state.settings.phone || "";
  $("setGstin").value = state.settings.gstin || "";
  $("setFoodGst").value = state.settings.food_gst_rate || "5.0";
  $("setLiquorTax").value = state.settings.liquor_tax_rate || "0.0";
  $("setServiceCharge").value = state.settings.service_charge_rate || "0.0";
  $("setPaperWidth").value = state.settings.paper_width || "80mm";
  $("setAutoPrint").checked = state.settings.auto_print === "true";

  const printers = await api("/api/printers").catch(() => ({ printers: [] }));
  const sel = $("setPrinterName");
  sel.innerHTML = `<option value="auto">Default Windows Printer (auto)</option>`;
  (printers.printers || []).forEach((p) => {
    const opt = document.createElement("option");
    opt.value = p;
    opt.textContent = p;
    sel.appendChild(opt);
  });
  sel.value = state.settings.printer_name || "auto";
}

async function loadMenu() {
  state.menu = await api("/api/menu");
  renderCategoryPills();
  await runPosSearch();
  renderMenuTable();
  populateInventoryItemSelect();
}

async function loadStaff() {
  state.staff = await api("/api/staff");
  renderStaffTable();
  populateBillStaffSelect();
}

async function loadTables() {
  state.tables = await api("/api/tables");
  renderTablesStrip();
  renderTablesManage();
}

async function loadOffers() {
  state.offers = await api("/api/offers");
  renderOffersTable();
  populateBillOfferSelect();
}

async function loadPurchases() {
  const rows = await api("/api/inventory/purchases");
  $("purchasesTableBody").innerHTML = rows
    .map(
      (r) => `<tr>
        <td>${r.created_at.slice(0, 10)}</td>
        <td>${r.item_name}</td>
        <td>+${r.qty_added}</td>
        <td>${money(r.cost_paid)}</td>
        <td>${r.supplier || "-"}</td>
      </tr>`
    )
    .join("");
}

// ---------------------------------------------------------------------------
// POS: Tables, Smart Search & Billing
// ---------------------------------------------------------------------------
function renderTablesStrip() {
  $("tablesStrip").innerHTML = state.tables
    .map((t) => {
      const selected = state.activeBill && state.activeBill.table_id === t.id ? "selected" : "";
      const amt = t.active_bill_total ? money(t.active_bill_total) : t.status;
      return `<button class="table-card ${t.status} ${selected}" data-tid="${t.id}">
        <div class="t-name"><span>${t.name}</span><span style="font-size:10px;color:var(--muted)">${t.zone}</span></div>
        <div class="t-staff">${t.staff_name || "Unassigned"}</div>
        <div class="t-amt">${amt}</div>
      </button>`;
    })
    .join("");

  document.querySelectorAll(".table-card").forEach((card) => {
    card.addEventListener("click", () => openTableBill(Number(card.dataset.tid)));
  });
}

async function openTableBill(tableId) {
  state.activeBill = await api("/api/bills", {
    method: "POST",
    body: JSON.stringify({ table_id: tableId }),
  });
  await loadTables();
  renderActiveBill();
  $("posSearchInput").focus();
}

function renderCategoryPills() {
  const cats = ["ALL", ...new Set(state.menu.map((m) => m.category))];
  $("categoryPills").innerHTML = cats
    .map(
      (c) => `<button class="pill ${state.selectedCategory === c ? "active" : ""}" data-cat="${c}">${c}</button>`
    )
    .join("");

  document.querySelectorAll("#categoryPills .pill").forEach((btn) => {
    btn.addEventListener("click", async () => {
      state.selectedCategory = btn.dataset.cat;
      renderCategoryPills();
      await runPosSearch();
    });
  });
}

async function runPosSearch() {
  const q = $("posSearchInput").value.trim();
  const params = new URLSearchParams({
    q,
    category: state.selectedCategory,
    item_type: state.selectedType,
  });
  state.posMenu = await api(`/api/menu?${params.toString()}`);
  state.kbIndex = 0;
  renderPosMenuGrid();
}

function renderPosMenuGrid() {
  const grid = $("posMenuGrid");
  if (!state.posMenu.length) {
    grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1">No matching items found.</div>`;
    return;
  }
  grid.innerHTML = state.posMenu
    .map((m, idx) => {
      const low = m.stock_qty <= m.low_stock_threshold ? "low" : "";
      const activeKb = idx === state.kbIndex ? "kb-active" : "";
      return `<div class="menu-card ${activeKb}" data-mid="${m.id}">
        <div class="mc-top">
          <span class="mc-name">${m.name}</span>
          ${m.short_code ? `<span class="mc-code">${m.short_code}</span>` : ""}
        </div>
        <div class="mc-bottom">
          <span class="mc-price">${money(m.selling_price)}</span>
          <span class="mc-stock ${low}">Stk: ${m.stock_qty} ${m.unit}</span>
        </div>
      </div>`;
    })
    .join("");

  document.querySelectorAll(".menu-card").forEach((card) => {
    card.addEventListener("click", () => addItemToActiveBill(Number(card.dataset.mid)));
  });
}

async function addItemToActiveBill(menuItemId) {
  if (!state.activeBill) {
    // Auto-create Walk-In bill if none selected so staff is never blocked!
    state.activeBill = await api("/api/bills", {
      method: "POST",
      body: JSON.stringify({ table_name: "Walk-in" }),
    });
  }
  state.activeBill = await api(`/api/bills/${state.activeBill.id}/items`, {
    method: "POST",
    body: JSON.stringify({ menu_item_id: menuItemId, qty: 1 }),
  });
  renderActiveBill();
  await Promise.all([loadTables(), loadMenu()]);
}

function populateBillStaffSelect() {
  $("billStaffSelect").innerHTML =
    `<option value="">-- Select Staff --</option>` +
    state.staff.map((s) => `<option value="${s.id}">${s.name} (${s.role})</option>`).join("");
}

function populateBillOfferSelect() {
  const activeOffers = state.offers.filter((o) => o.is_active === 1);
  $("billOfferSelect").innerHTML =
    `<option value="">No Offer</option>` +
    activeOffers
      .map(
        (o) =>
          `<option value="${o.id}">${o.name} (${o.discount_type === "PERCENT" ? o.discount_value + "%" : "₹" + o.discount_value})</option>`
      )
      .join("");
}

function renderActiveBill() {
  const b = state.activeBill;
  if (!b) {
    $("activeBillNumber").textContent = "Select a Table";
    $("activeBillMeta").textContent = "Click any table or Walk-In to start billing";
    $("activeBillStatus").textContent = "IDLE";
    $("billStaffRow").style.display = "none";
    $("billAdjustments").style.display = "none";
    $("billTotals").style.display = "none";
    $("billActions").style.display = "none";
    $("billItemsList").innerHTML = `<div class="empty-state">No active bill selected.</div>`;
    return;
  }

  $("activeBillNumber").textContent = `${b.bill_number} — ${b.table_name}`;
  $("activeBillMeta").textContent = `Created: ${b.created_at.replace("T", " ").slice(0, 16)}`;
  $("activeBillStatus").textContent = b.status;

  $("billStaffRow").style.display = "flex";
  $("billStaffSelect").value = b.staff_id || "";
  $("billAdjustments").style.display = "flex";
  $("billOfferSelect").value = b.offer_id || "";
  $("billDiscountType").value = b.discount_type || "PERCENT";
  $("billDiscountValue").value = b.discount_value || 0;

  if (!b.items || !b.items.length) {
    $("billItemsList").innerHTML = `<div class="empty-state">Search or tap items on the left to add to this bill.</div>`;
  } else {
    $("billItemsList").innerHTML = b.items
      .map(
        (it) => `<div class="bill-item-row">
          <div>
            <div class="bi-name">${it.item_name}</div>
            <div class="bi-sub">${money(it.unit_price)} &bull; Tax ${it.tax_rate}%</div>
          </div>
          <div class="qty-ctrl">
            <button class="qty-btn" data-act="dec" data-lid="${it.id}" data-qty="${it.qty}">-</button>
            <span>${it.qty}</span>
            <button class="qty-btn" data-act="inc" data-lid="${it.id}" data-qty="${it.qty}">+</button>
          </div>
          <div class="bi-amt">${money(it.line_subtotal)}</div>
        </div>`
      )
      .join("");

    document.querySelectorAll(".qty-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const lid = Number(btn.dataset.lid);
        const curQty = Number(btn.dataset.qty);
        const nextQty = btn.dataset.act === "inc" ? curQty + 1 : curQty - 1;
        state.activeBill = await api(`/api/bills/${b.id}/items/${lid}`, {
          method: "PUT",
          body: JSON.stringify({ qty: nextQty }),
        });
        renderActiveBill();
        await Promise.all([loadTables(), loadMenu()]);
      });
    });
  }

  $("billTotals").style.display = "flex";
  $("totSubtotal").textContent = money(b.subtotal);
  $("rowOfferDisc").style.display = b.offer_discount > 0 ? "flex" : "none";
  $("totOfferDisc").textContent = `-${money(b.offer_discount)}`;
  $("rowManualDisc").style.display = b.discount_amount > 0 ? "flex" : "none";
  $("totManualDisc").textContent = `-${money(b.discount_amount)}`;
  $("totFoodGst").textContent = money(b.food_tax_amount);
  $("totLiquorTax").textContent = money(b.liquor_tax_amount);
  $("rowServiceCharge").style.display = b.service_charge_amount > 0 ? "flex" : "none";
  $("totServiceCharge").textContent = money(b.service_charge_amount);
  $("totGrandTotal").textContent = money(b.grand_total);

  $("billActions").style.display = "block";
  document.querySelectorAll(".pay-btn").forEach((pb) => {
    pb.classList.toggle("active", pb.dataset.pay === b.payment_mode);
  });
}

function setupPosEvents() {
  $("btnWalkIn").addEventListener("click", async () => {
    state.activeBill = await api("/api/bills", {
      method: "POST",
      body: JSON.stringify({ table_name: "Walk-in" }),
    });
    renderActiveBill();
    $("posSearchInput").focus();
  });

  // Smart search with keyboard navigation (ArrowUp/ArrowDown/Enter)
  const searchInput = $("posSearchInput");
  searchInput.addEventListener("input", () => runPosSearch());
  searchInput.addEventListener("keydown", (e) => {
    if (!state.posMenu.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      state.kbIndex = (state.kbIndex + 1) % state.posMenu.length;
      renderPosMenuGrid();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      state.kbIndex = (state.kbIndex - 1 + state.posMenu.length) % state.posMenu.length;
      renderPosMenuGrid();
    } else if (e.key === "Enter") {
      e.preventDefault();
      const chosen = state.posMenu[state.kbIndex];
      if (chosen) {
        addItemToActiveBill(chosen.id);
        searchInput.select();
      }
    }
  });

  // Global Ctrl+K shortcut to jump straight to search
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      searchInput.focus();
      searchInput.select();
    }
  });

  $("btnClearSearch").addEventListener("click", () => {
    searchInput.value = "";
    runPosSearch();
    searchInput.focus();
  });

  document.querySelectorAll(".type-toggle .pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".type-toggle .pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.selectedType = btn.dataset.type;
      runPosSearch();
    });
  });

  $("billStaffSelect").addEventListener("change", async () => {
    if (!state.activeBill) return;
    const sid = $("billStaffSelect").value ? Number($("billStaffSelect").value) : null;
    state.activeBill = await api(`/api/bills/${state.activeBill.id}`, {
      method: "PUT",
      body: JSON.stringify({ staff_id: sid }),
    });
    renderActiveBill();
  });

  $("billOfferSelect").addEventListener("change", async () => {
    if (!state.activeBill) return;
    const val = $("billOfferSelect").value;
    state.activeBill = await api(`/api/bills/${state.activeBill.id}`, {
      method: "PUT",
      body: JSON.stringify(val ? { offer_id: Number(val) } : { clear_offer: true }),
    });
    renderActiveBill();
  });

  $("btnApplyDiscount").addEventListener("click", async () => {
    if (!state.activeBill) return;
    state.activeBill = await api(`/api/bills/${state.activeBill.id}`, {
      method: "PUT",
      body: JSON.stringify({
        discount_type: $("billDiscountType").value,
        discount_value: Number($("billDiscountValue").value || 0),
      }),
    });
    renderActiveBill();
    toast("Discount updated! Click Print/Reprint if needed.");
  });

  document.querySelectorAll(".pay-btn").forEach((pb) => {
    pb.addEventListener("click", async () => {
      if (!state.activeBill) return;
      state.activeBill = await api(`/api/bills/${state.activeBill.id}`, {
        method: "PUT",
        body: JSON.stringify({ payment_mode: pb.dataset.pay }),
      });
      renderActiveBill();
    });
  });

  $("btnPrintBill").addEventListener("click", async () => {
    if (!state.activeBill) return;
    const res = await api(`/api/bills/${state.activeBill.id}/print`, { method: "POST" });
    state.activeBill = res.bill;
    renderActiveBill();
    await loadTables();
    $("receiptPreviewText").textContent = res.receipt_text;
    $("printerDispatchStatus").textContent = `Printer status: ${res.printer.message}`;
    $("printReceiptModal").style.display = "grid";
  });

  $("btnSettleBill").addEventListener("click", async () => {
    if (!state.activeBill) return;
    const mode = state.activeBill.payment_mode || "CASH";
    await api(`/api/bills/${state.activeBill.id}/settle`, {
      method: "POST",
      body: JSON.stringify({ payment_mode: mode }),
    });
    toast(`Bill ${state.activeBill.bill_number} settled (${mode})`);
    state.activeBill = null;
    renderActiveBill();
    await loadTables();
  });

  $("btnCancelBill").addEventListener("click", async () => {
    if (!state.activeBill) return;
    if (!confirm(`Void bill ${state.activeBill.bill_number} and restore stock?`)) return;
    await api(`/api/bills/${state.activeBill.id}/cancel`, { method: "POST" });
    toast("Bill voided & stock restored");
    state.activeBill = null;
    renderActiveBill();
    await Promise.all([loadTables(), loadMenu()]);
  });

  $("btnReopenRecent").addEventListener("click", openRecentBillsModal);
  $("btnCloseReceipt").addEventListener("click", () => ($("printReceiptModal").style.display = "none"));
  $("btnBrowserPrint").addEventListener("click", () => window.print());
  $("btnCloseModal").addEventListener("click", () => ($("modalBackdrop").style.display = "none"));
}

async function openRecentBillsModal() {
  const bills = await api("/api/bills?limit=20");
  $("modalTitle").textContent = "Recent Bills (Select to Edit Discount & Reprint)";
  $("modalBody").innerHTML = `<div class="table-wrap"><table class="data-table compact">
    <thead><tr><th>Bill #</th><th>Table</th><th>Total</th><th>Status</th><th></th></tr></thead>
    <tbody>
      ${bills
        .filter((b) => b.status !== "CANCELLED")
        .map(
          (b) => `<tr>
            <td>${b.bill_number}</td>
            <td>${b.table_name}</td>
            <td>${money(b.grand_total)}</td>
            <td>${b.status}</td>
            <td><button class="btn btn-xs btn-primary" data-bid="${b.id}">Load</button></td>
          </tr>`
        )
        .join("")}
    </tbody>
  </table></div>`;
  $("modalBackdrop").style.display = "grid";

  $("modalBody")
    .querySelectorAll("button[data-bid]")
    .forEach((btn) => {
      btn.addEventListener("click", async () => {
        state.activeBill = await api(`/api/bills/${btn.dataset.bid}`);
        $("modalBackdrop").style.display = "none";
        renderActiveBill();
      });
    });
}

// ---------------------------------------------------------------------------
// Management Tabs (Menu, Inventory, Staff, Tables, Offers, Settings, Reports)
// ---------------------------------------------------------------------------
function renderMenuTable() {
  const q = ($("menuFilterInput").value || "").toLowerCase();
  const rows = state.menu.filter(
    (m) => !q || m.name.toLowerCase().includes(q) || (m.short_code || "").toLowerCase().includes(q)
  );
  $("menuTableBody").innerHTML = rows
    .map((m) => {
      const margin = m.selling_price - m.cost_price;
      return `<tr>
        <td><span class="mc-code">${m.short_code || "-"}</span></td>
        <td><strong>${m.name}</strong></td>
        <td>${m.item_type}</td>
        <td>${m.category}</td>
        <td><input class="inline-num" type="number" step="1" value="${m.cost_price}" data-field="cost_price" data-id="${m.id}" /></td>
        <td><input class="inline-num" type="number" step="1" value="${m.selling_price}" data-field="selling_price" data-id="${m.id}" /></td>
        <td style="color:var(--green)">${money(margin)}</td>
        <td><input class="inline-num" type="number" step="1" value="${m.stock_qty}" data-field="stock_qty" data-id="${m.id}" /></td>
        <td><button class="btn btn-xs btn-outline btn-save-menu" data-id="${m.id}">Save</button></td>
      </tr>`;
    })
    .join("");

  document.querySelectorAll(".btn-save-menu").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      const cp = Number(document.querySelector(`input[data-id="${id}"][data-field="cost_price"]`).value);
      const sp = Number(document.querySelector(`input[data-id="${id}"][data-field="selling_price"]`).value);
      const stk = Number(document.querySelector(`input[data-id="${id}"][data-field="stock_qty"]`).value);
      await api(`/api/menu/${id}`, {
        method: "PUT",
        body: JSON.stringify({ cost_price: cp, selling_price: sp, stock_qty: stk }),
      });
      toast("Price & stock updated!");
      await loadMenu();
    });
  });
}

function populateInventoryItemSelect() {
  $("invItemSelect").innerHTML =
    `<option value="">-- General / Other Purchase --</option>` +
    state.menu.map((m) => `<option value="${m.id}">${m.name} (Cur: ${m.stock_qty} ${m.unit})</option>`).join("");
}

function renderStaffTable() {
  $("staffTableBody").innerHTML = state.staff
    .map(
      (s) => `<tr>
        <td><strong>${s.name}</strong></td>
        <td>${s.role}</td>
        <td>${s.phone || "-"}</td>
        <td>${s.assigned_tables || "None"}</td>
      </tr>`
    )
    .join("");
}

function renderTablesManage() {
  $("tablesManageBody").innerHTML = state.tables
    .map(
      (t) => `<tr>
        <td><strong>${t.name}</strong></td>
        <td>${t.zone}</td>
        <td>${t.capacity}</td>
        <td>
          <select class="input-sm table-staff-assign" data-tid="${t.id}">
            <option value="">Unassigned</option>
            ${state.staff
              .map(
                (s) => `<option value="${s.id}" ${t.assigned_staff_id === s.id ? "selected" : ""}>${s.name}</option>`
              )
              .join("")}
          </select>
        </td>
      </tr>`
    )
    .join("");

  document.querySelectorAll(".table-staff-assign").forEach((sel) => {
    sel.addEventListener("change", async () => {
      const tid = Number(sel.dataset.tid);
      const sid = sel.value ? Number(sel.value) : null;
      await api(`/api/tables/${tid}`, {
        method: "PUT",
        body: JSON.stringify({ assigned_staff_id: sid }),
      });
      toast("Table staff assignment updated");
      await Promise.all([loadTables(), loadStaff()]);
    });
  });
}

function renderOffersTable() {
  $("offersTableBody").innerHTML = state.offers
    .map(
      (o) => `<tr>
        <td><strong>${o.name}</strong></td>
        <td>${o.day_of_week}</td>
        <td>${o.applies_to}</td>
        <td>${o.discount_type === "PERCENT" ? o.discount_value + "%" : "₹" + o.discount_value}</td>
        <td>
          <button class="btn btn-xs ${o.is_active ? "btn-success" : "btn-ghost"} toggle-offer" data-oid="${o.id}" data-active="${o.is_active}">
            ${o.is_active ? "ON" : "OFF"}
          </button>
        </td>
      </tr>`
    )
    .join("");

  document.querySelectorAll(".toggle-offer").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const next = btn.dataset.active === "1" ? 0 : 1;
      await api(`/api/offers/${btn.dataset.oid}`, {
        method: "PUT",
        body: JSON.stringify({ is_active: next }),
      });
      await loadOffers();
    });
  });
}

async function loadDailyReport() {
  const dt = $("reportDateInput").value || new Date().toISOString().slice(0, 10);
  const data = await api(`/api/reports/daily?date=${dt}`);
  const s = data.summary;
  $("dailyKpis").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Bills</div><div class="kpi-val">${s.bill_count}</div></div>
    <div class="kpi-card"><div class="kpi-label">Net Revenue</div><div class="kpi-val">${money(s.net_revenue)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Tax (GST+VAT)</div><div class="kpi-val">${money(s.total_tax)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Discounts</div><div class="kpi-val">${money(s.total_discounts)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Est. Profit</div><div class="kpi-val ${s.estimated_profit >= 0 ? "pos" : "neg"}">${money(s.estimated_profit)}</div></div>
  `;
  $("dailyTopItems").innerHTML = data.top_items.length
    ? data.top_items.map((i) => `<tr><td>${i.item_name}</td><td>${i.qty_sold}</td><td>${money(i.revenue)}</td></tr>`).join("")
    : `<tr><td colspan="3" class="muted">No sales on this date</td></tr>`;

  $("dailyStaffSales").innerHTML = data.staff_performance.length
    ? data.staff_performance.map((st) => `<tr><td>${st.staff_name}</td><td>${st.bills_handled}</td><td>${money(st.total_sales)}</td></tr>`).join("")
    : `<tr><td colspan="3" class="muted">No bills yet</td></tr>`;
}

async function loadMonthlyReport() {
  const m = $("reportMonthInput").value || new Date().toISOString().slice(0, 7);
  const data = await api(`/api/reports/monthly?month=${m}`);
  const s = data.summary;
  $("monthlyKpis").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Total Collected</div><div class="kpi-val">${money(s.total_collected)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Sales (Ex-Tax)</div><div class="kpi-val">${money(s.net_sales_ex_tax)}</div></div>
    <div class="kpi-card"><div class="kpi-label">COGS (Cost Sold)</div><div class="kpi-val">${money(s.total_cogs)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Stock Purchased</div><div class="kpi-val">${money(s.inventory_cost_paid)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Op. Expenses</div><div class="kpi-val">${money(s.operating_expenses)}</div></div>
  `;
  const pnl = s.net_profit_loss;
  const cls = pnl >= 0 ? "profit" : "loss";
  const label = pnl >= 0 ? "NET MONTHLY PROFIT" : "NET MONTHLY LOSS";
  $("monthlyPnlBanner").className = `pnl-banner ${cls}`;
  $("monthlyPnlBanner").innerHTML = `<span>${label} (${m})</span><span>${money(pnl)}</span>`;
}

function setupManagementEvents() {
  $("menuFilterInput").addEventListener("input", renderMenuTable);

  $("invItemSelect").addEventListener("change", () => {
    const id = Number($("invItemSelect").value);
    const found = state.menu.find((m) => m.id === id);
    if (found) $("invItemName").value = found.name;
  });

  $("stockPurchaseForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const mid = $("invItemSelect").value ? Number($("invItemSelect").value) : null;
    await api("/api/inventory/purchase", {
      method: "POST",
      body: JSON.stringify({
        menu_item_id: mid,
        item_name: $("invItemName").value,
        qty_added: Number($("invQtyAdded").value),
        cost_paid: Number($("invCostPaid").value),
        supplier: $("invSupplier").value,
        note: $("invNote").value,
      }),
    });
    toast("Stock added & purchase cost logged!");
    e.target.reset();
    await Promise.all([loadMenu(), loadPurchases(), loadMonthlyReport()]);
  });

  $("settingsForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    await api("/api/settings", {
      method: "PUT",
      body: JSON.stringify({
        restaurant_name: $("setRestName").value,
        address: $("setAddress").value,
        phone: $("setPhone").value,
        gstin: $("setGstin").value,
        food_gst_rate: $("setFoodGst").value,
        liquor_tax_rate: $("setLiquorTax").value,
        service_charge_rate: $("setServiceCharge").value,
        printer_name: $("setPrinterName").value,
        paper_width: $("setPaperWidth").value,
        auto_print: $("setAutoPrint").checked ? "true" : "false",
      }),
    });
    toast("GST & Printer settings saved!");
    await loadSettings();
  });

  $("btnLoadDaily").addEventListener("click", loadDailyReport);
  $("btnLoadMonthly").addEventListener("click", loadMonthlyReport);

  $("expenseForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const m = $("reportMonthInput").value || new Date().toISOString().slice(0, 7);
    await api("/api/expenses", {
      method: "POST",
      body: JSON.stringify({
        title: $("expTitle").value,
        category: $("expCategory").value,
        amount: Number($("expAmount").value),
        expense_date: `${m}-01`,
      }),
    });
    toast("Expense logged!");
    e.target.reset();
    await loadMonthlyReport();
  });

  // Add Menu Item Modal
  $("btnOpenAddMenu").addEventListener("click", () => {
    $("modalTitle").textContent = "Add Food / Liquor Item";
    $("modalBody").innerHTML = `<form id="addMenuForm" class="form-stack">
      <label>Item Name <input name="name" required placeholder="e.g. Cheese Corn Nuggets" /></label>
      <div class="form-row-2">
        <label>Short Code (Fast Search) <input name="short_code" placeholder="CCN" /></label>
        <label>Type <select name="item_type"><option value="FOOD">FOOD</option><option value="LIQUOR">LIQUOR</option></select></label>
      </div>
      <div class="form-row-2">
        <label>Category <input name="category" required placeholder="Starters / Whisky / Beer" /></label>
        <label>Unit <input name="unit" value="plate" /></label>
      </div>
      <div class="form-row-3">
        <label>Cost Price (₹) <input name="cost_price" type="number" step="0.5" required value="60" /></label>
        <label>Selling Price (₹) <input name="selling_price" type="number" step="0.5" required value="180" /></label>
        <label>Initial Stock <input name="stock_qty" type="number" step="1" value="20" /></label>
      </div>
      <button type="submit" class="btn btn-primary">Save Item</button>
    </form>`;
    $("modalBackdrop").style.display = "grid";
    $("addMenuForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await api("/api/menu", {
        method: "POST",
        body: JSON.stringify({
          name: fd.get("name"),
          short_code: fd.get("short_code"),
          item_type: fd.get("item_type"),
          category: fd.get("category"),
          unit: fd.get("unit"),
          cost_price: Number(fd.get("cost_price")),
          selling_price: Number(fd.get("selling_price")),
          stock_qty: Number(fd.get("stock_qty")),
        }),
      });
      $("modalBackdrop").style.display = "none";
      toast("Menu item added!");
      await loadMenu();
    });
  });

  // Add Staff Modal
  $("btnAddStaffModal").addEventListener("click", () => {
    $("modalTitle").textContent = "Add Staff Member";
    $("modalBody").innerHTML = `<form id="addStaffForm" class="form-stack">
      <label>Full Name <input name="name" required /></label>
      <label>Role <select name="role"><option>Waiter</option><option>Bartender</option><option>Cashier / Manager</option></select></label>
      <label>Phone <input name="phone" /></label>
      <button type="submit" class="btn btn-primary">Add Staff</button>
    </form>`;
    $("modalBackdrop").style.display = "grid";
    $("addStaffForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await api("/api/staff", {
        method: "POST",
        body: JSON.stringify({ name: fd.get("name"), role: fd.get("role"), phone: fd.get("phone") }),
      });
      $("modalBackdrop").style.display = "none";
      toast("Staff added!");
      await loadStaff();
    });
  });

  // Add Table Modal
  $("btnAddTableModal").addEventListener("click", () => {
    $("modalTitle").textContent = "Add Table";
    $("modalBody").innerHTML = `<form id="addTableForm" class="form-stack">
      <label>Table Name <input name="name" required placeholder="e.g. T7 or Roof-1" /></label>
      <div class="form-row-2">
        <label>Zone <input name="zone" value="Main Hall" /></label>
        <label>Seats <input name="capacity" type="number" value="4" /></label>
      </div>
      <button type="submit" class="btn btn-primary">Add Table</button>
    </form>`;
    $("modalBackdrop").style.display = "grid";
    $("addTableForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await api("/api/tables", {
        method: "POST",
        body: JSON.stringify({ name: fd.get("name"), zone: fd.get("zone"), capacity: Number(fd.get("capacity")) }),
      });
      $("modalBackdrop").style.display = "none";
      toast("Table added!");
      await loadTables();
    });
  });

  // Add Offer Modal
  $("btnAddOfferModal").addEventListener("click", () => {
    $("modalTitle").textContent = "Create Weekly Offer";
    $("modalBody").innerHTML = `<form id="addOfferForm" class="form-stack">
      <label>Offer Name <input name="name" required placeholder="e.g. Friday 20% Off Starters" /></label>
      <div class="form-row-2">
        <label>Day <select name="day_of_week"><option>ALL</option><option>Mon</option><option>Tue</option><option>Wed</option><option>Thu</option><option>Fri</option><option>Sat</option><option>Sun</option></select></label>
        <label>Applies To <input name="applies_to" value="ALL" placeholder="ALL / FOOD / LIQUOR / Beer" /></label>
      </div>
      <div class="form-row-2">
        <label>Type <select name="discount_type"><option value="PERCENT">PERCENT</option><option value="FLAT">FLAT</option></select></label>
        <label>Value <input name="discount_value" type="number" step="0.5" required value="15" /></label>
      </div>
      <button type="submit" class="btn btn-primary">Create Offer</button>
    </form>`;
    $("modalBackdrop").style.display = "grid";
    $("addOfferForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await api("/api/offers", {
        method: "POST",
        body: JSON.stringify({
          name: fd.get("name"),
          day_of_week: fd.get("day_of_week"),
          applies_to: fd.get("applies_to"),
          discount_type: fd.get("discount_type"),
          discount_value: Number(fd.get("discount_value")),
        }),
      });
      $("modalBackdrop").style.display = "none";
      toast("Offer created!");
      await loadOffers();
    });
  });
}

initApp();
