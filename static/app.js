const LOCAL_BILLS_KEY = "copperbar_open_bills_v1";
const SETTLED_BILLS_KEY = "copperbar_settled_bills_v1";

function todayLocal() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

const state = {
  menu: [],
  posMenu: [],
  tables: [],
  staff: [],
  offers: [],
  settings: {},
  activeBill: null,
  localBills: JSON.parse(localStorage.getItem(LOCAL_BILLS_KEY) || "{}"),
  settledBills: JSON.parse(localStorage.getItem(SETTLED_BILLS_KEY) || "[]"),
  lastMonthlyData: null,
  selectedType: "ALL",
  selectedCategory: "ALL",
  kbIndex: -1, // Only highlight when actively navigating search via keyboard
};

function saveSettledBillLocal(bill) {
  if (!bill) return;
  const record = {
    ...bill,
    settled_date: todayLocal(),
  };
  state.settledBills = [record, ...state.settledBills.filter((x) => x.bill_number !== bill.bill_number)].slice(0, 500);
  try {
    localStorage.setItem(SETTLED_BILLS_KEY, JSON.stringify(state.settledBills));
  } catch (_) {}
}

function saveLocalBill(bill) {
  if (!bill) return;
  const key = bill.table_id ? `tbl_${bill.table_id}` : `bill_${bill.id}`;
  if (bill.status === "PAID" || bill.status === "CANCELLED") {
    delete state.localBills[key];
  } else {
    state.localBills[key] = bill;
  }
  try {
    localStorage.setItem(LOCAL_BILLS_KEY, JSON.stringify(state.localBills));
  } catch (_) {}
}

function clearLocalBill(bill) {
  if (!bill) return;
  const key = bill.table_id ? `tbl_${bill.table_id}` : `bill_${bill.id}`;
  delete state.localBills[key];
  try {
    localStorage.setItem(LOCAL_BILLS_KEY, JSON.stringify(state.localBills));
  } catch (_) {}
}

let billSyncQueue = Promise.resolve();
const $ = (id) => document.getElementById(id);

function toast(msg) {
  const el = $("toast");
  el.textContent = msg;
  el.style.display = "block";
  clearTimeout(toast._t);
  toast._t = setTimeout(() => (el.style.display = "none"), 2200);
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

function enqueueBillSync(fn) {
  billSyncQueue = billSyncQueue.then(fn).catch((err) => {
    toast(err.message || "Sync error");
  });
  return billSyncQueue;
}

function money(val) {
  const cur = state.settings.currency || "₹";
  return `${cur}${Number(val || 0).toFixed(2)}`;
}

// ---------------------------------------------------------------------------
// Zero-lag Client-Side Smart Search (i3 / Pentium friendly)
// ---------------------------------------------------------------------------
function scoreItemLocal(item, query) {
  const q = query.trim().toLowerCase();
  if (!q) return 1 + Number(item.order_count || 0) * 0.1;

  const name = (item.name || "").toLowerCase();
  const code = (item.short_code || "").toLowerCase();
  const aliases = (item.aliases || "").toLowerCase();
  const cat = (item.category || "").toLowerCase();
  const words = name.split(/\s+/).filter(Boolean);
  const initials = words.map((w) => w[0]).join("");
  const pop = Math.min(Number(item.order_count || 0) * 0.05, 15);

  if (code && q === code) return 200 + pop;
  if (code && code.startsWith(q)) return 160 + pop;
  if (initials === q) return 155 + pop;
  if (initials.startsWith(q)) return 135 + pop;
  if (name.startsWith(q)) return 120 + pop;
  if (words.some((w) => w.startsWith(q))) return 100 + pop;
  if (name.includes(q)) return 80 + pop;
  if (aliases.includes(q)) return 65 + pop;
  if (cat.includes(q)) return 50 + pop;
  return 0;
}

function runPosSearchLocal(fromTyping = false) {
  const q = $("posSearchInput").value.trim();
  const scored = [];
  for (const item of state.menu) {
    if (state.selectedType !== "ALL" && item.item_type !== state.selectedType) continue;
    if (state.selectedCategory !== "ALL" && item.category !== state.selectedCategory) continue;
    const sc = scoreItemLocal(item, q);
    if (sc > 0) scored.push([sc, item]);
  }
  scored.sort((a, b) => b[0] - a[0] || a[1].name.localeCompare(b[1].name));
  state.posMenu = scored.map((p) => p[1]);
  state.kbIndex = fromTyping && q && state.posMenu.length ? 0 : -1;
  renderPosMenuGrid();
}

// ---------------------------------------------------------------------------
// Init & Navigation
// ---------------------------------------------------------------------------
async function initApp() {
  const today = todayLocal();
  const monthStart = `${today.slice(0, 7)}-01`;
  $("reportDateInput").value = today;
  $("reportMonthInput").value = today.slice(0, 7);
  $("reportFromDate").value = monthStart;
  $("reportToDate").value = today;

  setupNavigation();
  setupPosEvents();
  setupManagementEvents();

  await Promise.all([loadSettings(), loadStaff(), loadTables(), loadOffers(), loadMenu()]);
  // Preload daily & monthly reports in background so switching tabs is instant
  Promise.all([loadDailyReport(), loadMonthlyReport()]).catch(() => {});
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
        await Promise.all([loadDailyReport(), loadMonthlyReport()]);
      } else if (tab === "staff") {
        await Promise.all([loadStaff(), loadTables()]);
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
  updateGstPreview();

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
  runPosSearchLocal(false);
  renderMenuTable();
}

async function loadStaff() {
  state.staff = await api("/api/staff");
  renderStaffTable();
  renderStaffStatusBar();
  populateBillStaffSelect();
}

async function loadTables() {
  state.tables = await api("/api/tables");
  // Merge locally persisted open bills so serverless cold starts never hide an open table's total
  for (const t of state.tables) {
    const cached = state.localBills[`tbl_${t.id}`];
    if (cached && (!t.active_bill_total || (cached.items && cached.items.length > 0))) {
      t.active_bill_total = cached.grand_total;
      t.staff_name = cached.staff_name || t.staff_name;
      t.effective_staff_id = cached.staff_id || t.effective_staff_id;
      t.status = cached.status === "PRINTED" ? "BILLED" : "OCCUPIED";
    }
  }
  renderTablesStrip();
  renderTablesManage();
}

async function loadOffers() {
  state.offers = await api("/api/offers");
  renderOffersTable();
  populateBillOfferSelect();
}

// ---------------------------------------------------------------------------
// Free (Left) vs Occupied (Right Corner) Staff Status Bar
// ---------------------------------------------------------------------------
function renderStaffStatusBar() {
  // Compute occupied status live from active tables + backend occupied_tables
  const busyMap = new Map();
  for (const t of state.tables) {
    if ((t.status === "OCCUPIED" || t.status === "BILLED") && t.effective_staff_id) {
      const list = busyMap.get(t.effective_staff_id) || [];
      list.push(t.name);
      busyMap.set(t.effective_staff_id, list);
    }
  }
  if (state.activeBill && (state.activeBill.status === "OPEN" || state.activeBill.status === "PRINTED") && state.activeBill.staff_id) {
    const list = busyMap.get(state.activeBill.staff_id) || [];
    if (!list.includes(state.activeBill.table_name)) list.push(state.activeBill.table_name);
    busyMap.set(state.activeBill.staff_id, list);
  }

  const freeHtml = [];
  const occHtml = [];
  for (const s of state.staff) {
    const tbls = busyMap.get(s.id);
    if (tbls && tbls.length) {
      occHtml.push(`<span class="staff-pill occ">${s.name} &bull; ${tbls.join(", ")}</span>`);
    } else {
      freeHtml.push(`<span class="staff-pill free">${s.name}</span>`);
    }
  }

  $("freeStaffPills").innerHTML = freeHtml.length ? freeHtml.join("") : `<span class="muted">None</span>`;
  $("occupiedStaffPills").innerHTML = occHtml.length ? occHtml.join("") : `<span class="muted">None</span>`;
}

// ---------------------------------------------------------------------------
// POS: Tables, Smart Search & Optimistic Instant Billing
// ---------------------------------------------------------------------------
function syncTableCardLocally() {
  if (!state.activeBill || !state.activeBill.table_id) return;
  const tbl = state.tables.find((t) => t.id === state.activeBill.table_id);
  if (!tbl) return;
  tbl.active_bill_total = state.activeBill.grand_total;
  tbl.staff_name = state.activeBill.staff_name || tbl.staff_name;
  tbl.effective_staff_id = state.activeBill.staff_id || tbl.effective_staff_id;
  if (state.activeBill.status === "OPEN") tbl.status = "OCCUPIED";
  else if (state.activeBill.status === "PRINTED") tbl.status = "BILLED";
  renderTablesStrip();
  renderStaffStatusBar();
}

function recalculateBillLocally() {
  const b = state.activeBill;
  if (!b) return;
  let subtotal = 0;
  let eligibleOfferBase = 0;
  let foodTax = 0;
  let liquorTax = 0;

  const offer = b.offer_id ? state.offers.find((o) => Number(o.id) === Number(b.offer_id)) : null;

  for (const it of b.items) {
    const lineSub = Math.round(Number(it.qty) * Number(it.unit_price) * 100) / 100;
    it.line_subtotal = lineSub;
    subtotal += lineSub;
    if (offer) {
      const target = (offer.applies_to || "ALL").toUpperCase();
      if (
        target === "ALL" ||
        ((target === "FOOD" || target === "LIQUOR") && (it.item_type || "").toUpperCase() === target) ||
        (it.category || "").toUpperCase() === target
      ) {
        eligibleOfferBase += lineSub;
      }
    }
  }
  b.subtotal = Math.round(subtotal * 100) / 100;

  let offerDiscount = 0;
  if (offer && b.subtotal > 0) {
    b.offer_name = offer.name;
    if (offer.discount_type === "PERCENT") {
      offerDiscount = Math.round(eligibleOfferBase * (Number(offer.discount_value) / 100) * 100) / 100;
    } else {
      offerDiscount = Math.min(Number(offer.discount_value), eligibleOfferBase);
    }
  } else {
    b.offer_name = "";
  }
  b.offer_discount = offerDiscount;

  const afterOffer = Math.max(0, b.subtotal - offerDiscount);
  let manualDisc = 0;
  if ((b.discount_type || "PERCENT") === "PERCENT") {
    manualDisc = Math.round(afterOffer * (Math.min(100, Math.max(0, Number(b.discount_value || 0))) / 100) * 100) / 100;
  } else {
    manualDisc = Math.min(afterOffer, Math.max(0, Number(b.discount_value || 0)));
  }
  b.discount_amount = manualDisc;
  const taxable = Math.max(0, afterOffer - manualDisc);
  const ratio = b.subtotal > 0 ? taxable / b.subtotal : 1;
  for (const it of b.items) {
    const tx = Math.round(it.line_subtotal * ratio * (Number(it.tax_rate || 0) / 100) * 100) / 100;
    if (it.item_type === "LIQUOR") liquorTax += tx;
    else foodTax += tx;
  }
  b.food_tax_amount = Math.round(foodTax * 100) / 100;
  b.liquor_tax_amount = Math.round(liquorTax * 100) / 100;
  b.total_tax = Math.round((b.food_tax_amount + b.liquor_tax_amount) * 100) / 100;
  b.grand_total = Math.round((taxable + b.total_tax + Number(b.service_charge_amount || 0) + Number(b.extra_charge_amount || 0)) * 100) / 100;
}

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
}

async function openTableBill(tableId) {
  // Flush any pending item additions/edits on the current table before switching!
  await billSyncQueue;
  const cached = state.localBills[`tbl_${tableId}`];
  let serverBill = await api("/api/bills", {
    method: "POST",
    body: JSON.stringify({ table_id: tableId }),
  });

  // If serverless container reset (returned empty bill) while localBills has items, restore them cleanly!
  if (cached && cached.items && cached.items.length > 0 && (!serverBill.items || serverBill.items.length === 0)) {
    for (const it of cached.items) {
      const sizeMl = it.size_label === "60ml" ? 60 : (it.size_label === "30ml" ? 30 : null);
      serverBill = await api(`/api/bills/${serverBill.id}/items`, {
        method: "POST",
        body: JSON.stringify({ menu_item_id: it.menu_item_id, qty: it.qty, size_ml: sizeMl }),
      });
    }
    if (cached.staff_id || cached.discount_value || cached.extra_charge_amount || cached.offer_id) {
      serverBill = await api(`/api/bills/${serverBill.id}`, {
        method: "PUT",
        body: JSON.stringify({
          staff_id: cached.staff_id || undefined,
          offer_id: cached.offer_id || undefined,
          discount_label: cached.discount_label || "",
          discount_type: cached.discount_type || "PERCENT",
          discount_value: cached.discount_value || 0,
          extra_charge_label: cached.extra_charge_label || "",
          extra_charge_amount: cached.extra_charge_amount || 0,
        }),
      });
    }
  }

  state.activeBill = serverBill;
  saveLocalBill(state.activeBill);
  await loadTables();
  renderStaffStatusBar();
  populateBillStaffSelect();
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
}

function renderPosMenuGrid() {
  const grid = $("posMenuGrid");
  if (!state.posMenu.length) {
    grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1">No matching items found.</div>`;
    return;
  }
  grid.innerHTML = state.posMenu
    .map((m, idx) => {
      const activeKb = idx === state.kbIndex ? "kb-active" : "";
      if (m.item_type === "LIQUOR") {
        const p30 = money(m.selling_price);
        const p60 = money(m.price_60ml || m.selling_price * 2);
        return `<div class="menu-card ${activeKb}">
          <div>
            <div class="mc-top">
              <span class="mc-name">${m.name}</span>
              ${m.short_code ? `<span class="mc-code">${m.short_code}</span>` : ""}
            </div>
            <div class="mc-cat">${m.category}</div>
          </div>
          <div class="peg-btns">
            <button type="button" class="peg-btn" data-mid="${m.id}" data-ml="30">30ml<span>${p30}</span></button>
            <button type="button" class="peg-btn" data-mid="${m.id}" data-ml="60">60ml<span>${p60}</span></button>
          </div>
        </div>`;
      }
      return `<div class="menu-card food-clickable ${activeKb}" data-mid="${m.id}">
        <div>
          <div class="mc-top">
            <span class="mc-name">${m.name}</span>
            ${m.short_code ? `<span class="mc-code">${m.short_code}</span>` : ""}
          </div>
          <div class="mc-cat">${m.category}</div>
        </div>
        <div class="mc-bottom">
          <span class="mc-price">${money(m.selling_price)}</span>
          <span style="font-size:11px;color:var(--muted)">Tap to add</span>
        </div>
      </div>`;
    })
    .join("");
}

async function addItemToActiveBill(menuItemId, sizeMl) {
  if (!state.activeBill) {
    state.activeBill = await api("/api/bills", {
      method: "POST",
      body: JSON.stringify({ table_name: "Walk-in" }),
    });
  }
  const menuItem = state.menu.find((m) => m.id === menuItemId);
  if (menuItem) {
    const isLiq = menuItem.item_type === "LIQUOR";
    const sizeLabel = isLiq ? (sizeMl === 60 ? "60ml" : "30ml") : "";
    const dispName = isLiq ? `${menuItem.name} (${sizeLabel})` : menuItem.name;
    const price = isLiq && sizeMl === 60 && menuItem.price_60ml > 0 ? menuItem.price_60ml : menuItem.selling_price;
    const taxRate = isLiq ? Number(state.settings.liquor_tax_rate || 0) : Number(state.settings.food_gst_rate || 5);

    const existing = state.activeBill.items.find(
      (it) => it.menu_item_id === menuItemId && (it.size_label || "") === sizeLabel
    );
    if (existing) {
      existing.qty = Number(existing.qty) + 1;
    } else {
      state.activeBill.items.push({
        id: -Date.now(),
        menu_item_id: menuItemId,
        item_name: dispName,
        size_label: sizeLabel,
        item_type: menuItem.item_type,
        category: menuItem.category,
        qty: 1,
        unit_price: price,
        tax_rate: taxRate,
        line_subtotal: price,
      });
    }
    recalculateBillLocally();
    renderActiveBill();
    syncTableCardLocally();
  }

  const billId = state.activeBill.id;
  enqueueBillSync(async () => {
    const serverBill = await api(`/api/bills/${billId}/items`, {
      method: "POST",
      body: JSON.stringify({ menu_item_id: menuItemId, qty: 1, size_ml: sizeMl }),
    });
    if (state.activeBill && state.activeBill.id === billId) {
      state.activeBill = serverBill;
      renderActiveBill();
      syncTableCardLocally();
    }
  });
}

function populateBillStaffSelect() {
  const busyMap = new Map();
  for (const t of state.tables) {
    if ((t.status === "OCCUPIED" || t.status === "BILLED") && t.effective_staff_id) {
      busyMap.set(t.effective_staff_id, t.name);
    }
  }
  $("billStaffSelect").innerHTML =
    `<option value="">-- Select Staff --</option>` +
    state.staff
      .map((s) => {
        const busyTbl = busyMap.get(s.id);
        const tag = busyTbl ? `Occupied (${busyTbl})` : "Free";
        return `<option value="${s.id}">${s.name} — ${tag}</option>`;
      })
      .join("");
  if (state.activeBill) {
    $("billStaffSelect").value = state.activeBill.staff_id || "";
  }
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
  if (b) saveLocalBill(b);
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
  $("billDiscountLabel").value = b.discount_label || "";
  $("billDiscountType").value = b.discount_type || "PERCENT";
  $("billDiscountValue").value = b.discount_value || 0;
  $("billExtraLabel").value = b.extra_charge_label || "";
  $("billExtraAmount").value = b.extra_charge_amount || 0;

  if (!b.items || !b.items.length) {
    $("billItemsList").innerHTML = `<div class="empty-state">Search or tap items on the left to add to this bill.</div>`;
  } else {
    $("billItemsList").innerHTML = b.items
      .map(
        (it) => `<div class="bill-item-row" data-lid="${it.id}">
          <div>
            <div class="bi-name">${it.item_name}</div>
            <div class="bi-sub">
              ₹<input type="number" class="bi-price-edit" value="${it.unit_price}" data-lid="${it.id}" title="Customise item price" />
              &bull; Tax ${it.tax_rate}%
            </div>
          </div>
          <div class="qty-ctrl">
            <button type="button" class="qty-btn" data-act="dec" data-lid="${it.id}">-</button>
            <span class="qty-val">${it.qty}</span>
            <button type="button" class="qty-btn" data-act="inc" data-lid="${it.id}">+</button>
          </div>
          <div class="bi-amt">${money(it.line_subtotal)}</div>
        </div>`
      )
      .join("");
  }

  $("billTotals").style.display = "flex";
  $("totSubtotal").textContent = money(b.subtotal);
  $("rowOfferDisc").style.display = b.offer_discount > 0 ? "flex" : "none";
  $("totOfferDisc").textContent = `-${money(b.offer_discount)}`;
  $("rowManualDisc").style.display = b.discount_amount > 0 ? "flex" : "none";
  $("lblManualDisc").textContent = b.discount_label || "Special Discount";
  $("totManualDisc").textContent = `-${money(b.discount_amount)}`;
  $("totFoodGst").textContent = money(b.food_tax_amount);
  $("totLiquorTax").textContent = money(b.liquor_tax_amount);
  $("rowServiceCharge").style.display = b.service_charge_amount > 0 ? "flex" : "none";
  $("totServiceCharge").textContent = money(b.service_charge_amount);
  $("rowExtraCharge").style.display = b.extra_charge_amount > 0 ? "flex" : "none";
  $("lblExtraCharge").textContent = b.extra_charge_label || "Extra Charge";
  $("totExtraCharge").textContent = money(b.extra_charge_amount);
  $("totGrandTotal").textContent = money(b.grand_total);

  $("billActions").style.display = "block";
  document.querySelectorAll(".pay-btn").forEach((pb) => {
    pb.classList.toggle("active", pb.dataset.pay === b.payment_mode);
  });
}

function setupPosEvents() {
  // Delegated click for Tables strip
  $("tablesStrip").addEventListener("click", (e) => {
    const card = e.target.closest(".table-card");
    if (card) openTableBill(Number(card.dataset.tid));
  });

  // Delegated click for Category pills
  $("categoryPills").addEventListener("click", (e) => {
    const btn = e.target.closest(".pill");
    if (!btn) return;
    state.selectedCategory = btn.dataset.cat;
    renderCategoryPills();
    runPosSearchLocal(false);
  });

  // Delegated click for Menu Grid (Food cards + Drink 30ml/60ml buttons)
  $("posMenuGrid").addEventListener("click", (e) => {
    const pegBtn = e.target.closest(".peg-btn");
    if (pegBtn) {
      e.stopPropagation();
      addItemToActiveBill(Number(pegBtn.dataset.mid), Number(pegBtn.dataset.ml));
      return;
    }
    const foodCard = e.target.closest(".food-clickable");
    if (foodCard) {
      addItemToActiveBill(Number(foodCard.dataset.mid), null);
    }
  });

  // Delegated click for +/- buttons in Invoice (NEVER loses listener, instant optimistic update!)
  $("billItemsList").addEventListener("click", (e) => {
    const btn = e.target.closest(".qty-btn");
    if (!btn || !state.activeBill) return;
    const lid = Number(btn.dataset.lid);
    const line = state.activeBill.items.find((it) => Number(it.id) === lid);
    if (!line) return;

    const nextQty = btn.dataset.act === "inc" ? Number(line.qty) + 1 : Number(line.qty) - 1;
    if (nextQty <= 0) {
      state.activeBill.items = state.activeBill.items.filter((it) => Number(it.id) !== lid);
    } else {
      line.qty = nextQty;
    }
    recalculateBillLocally();
    renderActiveBill();
    syncTableCardLocally();

    const billId = state.activeBill.id;
    enqueueBillSync(async () => {
      // Wait for any optimistic negative ID to be resolved via server refresh if needed
      if (lid < 0) return;
      const serverBill = await api(`/api/bills/${billId}/items/${lid}`, {
        method: "PUT",
        body: JSON.stringify({ qty: nextQty }),
      });
      if (state.activeBill && state.activeBill.id === billId) {
        state.activeBill = serverBill;
        renderActiveBill();
        syncTableCardLocally();
      }
    });
  });

  // Delegated change for inline item price edit in Invoice
  $("billItemsList").addEventListener("change", (e) => {
    const inp = e.target.closest(".bi-price-edit");
    if (!inp || !state.activeBill) return;
    const lid = Number(inp.dataset.lid);
    const newPrice = Number(inp.value || 0);
    const line = state.activeBill.items.find((it) => Number(it.id) === lid);
    if (line) {
      line.unit_price = newPrice;
      recalculateBillLocally();
      renderActiveBill();
      syncTableCardLocally();
    }
    const billId = state.activeBill.id;
    enqueueBillSync(async () => {
      if (lid < 0) return;
      const serverBill = await api(`/api/bills/${billId}/items/${lid}`, {
        method: "PUT",
        body: JSON.stringify({ unit_price: newPrice }),
      });
      if (state.activeBill && state.activeBill.id === billId) {
        state.activeBill = serverBill;
        renderActiveBill();
        syncTableCardLocally();
      }
    });
  });

  $("btnWalkIn").addEventListener("click", async () => {
    await billSyncQueue;
    state.activeBill = await api("/api/bills", {
      method: "POST",
      body: JSON.stringify({ table_name: "Walk-in" }),
    });
    await loadTables();
    renderStaffStatusBar();
    renderActiveBill();
    $("posSearchInput").focus();
  });

  const searchInput = $("posSearchInput");
  searchInput.addEventListener("input", () => runPosSearchLocal(true));
  searchInput.addEventListener("keydown", (e) => {
    if (!state.posMenu.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      state.kbIndex = (state.kbIndex + 1 + state.posMenu.length) % state.posMenu.length;
      renderPosMenuGrid();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      state.kbIndex = (state.kbIndex - 1 + state.posMenu.length) % state.posMenu.length;
      renderPosMenuGrid();
    } else if (e.key === "Enter") {
      e.preventDefault();
      const idx = state.kbIndex >= 0 ? state.kbIndex : 0;
      const chosen = state.posMenu[idx];
      if (chosen) {
        addItemToActiveBill(chosen.id, chosen.item_type === "LIQUOR" ? 30 : null);
        searchInput.select();
      }
    }
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      searchInput.focus();
      searchInput.select();
    }
  });

  $("btnClearSearch").addEventListener("click", () => {
    searchInput.value = "";
    runPosSearchLocal(false);
    searchInput.focus();
  });

  document.querySelectorAll(".type-toggle .pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".type-toggle .pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.selectedType = btn.dataset.type;
      runPosSearchLocal(false);
    });
  });

  // Staff change on active bill: immediately syncs table card + Free/Occupied staff bar!
  $("billStaffSelect").addEventListener("change", async () => {
    if (!state.activeBill) return;
    const sid = $("billStaffSelect").value ? Number($("billStaffSelect").value) : null;
    const stf = state.staff.find((s) => s.id === sid);
    state.activeBill.staff_id = sid;
    state.activeBill.staff_name = stf ? stf.name : "";
    syncTableCardLocally();
    populateBillStaffSelect();

    const billId = state.activeBill.id;
    enqueueBillSync(async () => {
      state.activeBill = await api(`/api/bills/${billId}`, {
        method: "PUT",
        body: JSON.stringify({ staff_id: sid }),
      });
      await Promise.all([loadTables(), loadStaff()]);
      renderActiveBill();
    });
  });

  $("billOfferSelect").addEventListener("change", () => {
    if (!state.activeBill) return;
    const val = $("billOfferSelect").value;
    state.activeBill.offer_id = val ? Number(val) : null;
    recalculateBillLocally();
    renderActiveBill();
    syncTableCardLocally();
    const billId = state.activeBill.id;
    enqueueBillSync(async () => {
      const serverBill = await api(`/api/bills/${billId}`, {
        method: "PUT",
        body: JSON.stringify(val ? { offer_id: Number(val) } : { clear_offer: true }),
      });
      if (state.activeBill && state.activeBill.id === billId) {
        state.activeBill = serverBill;
        renderActiveBill();
        syncTableCardLocally();
      }
    });
  });

  $("btnApplyDiscount").addEventListener("click", () => {
    if (!state.activeBill) return;
    state.activeBill.discount_label = $("billDiscountLabel").value;
    state.activeBill.discount_type = $("billDiscountType").value;
    state.activeBill.discount_value = Number($("billDiscountValue").value || 0);
    recalculateBillLocally();
    renderActiveBill();
    syncTableCardLocally();
    toast("Special discount applied!");
    const billId = state.activeBill.id;
    const payload = {
      discount_label: state.activeBill.discount_label,
      discount_type: state.activeBill.discount_type,
      discount_value: state.activeBill.discount_value,
    };
    enqueueBillSync(async () => {
      const serverBill = await api(`/api/bills/${billId}`, { method: "PUT", body: JSON.stringify(payload) });
      if (state.activeBill && state.activeBill.id === billId) {
        state.activeBill = serverBill;
        renderActiveBill();
        syncTableCardLocally();
      }
    });
  });

  $("btnClearDiscount").addEventListener("click", () => {
    if (!state.activeBill) return;
    state.activeBill.discount_label = "";
    state.activeBill.discount_value = 0;
    recalculateBillLocally();
    renderActiveBill();
    syncTableCardLocally();
    toast("Discount removed.");
    const billId = state.activeBill.id;
    enqueueBillSync(async () => {
      const serverBill = await api(`/api/bills/${billId}`, {
        method: "PUT",
        body: JSON.stringify({ discount_label: "", discount_value: 0 }),
      });
      if (state.activeBill && state.activeBill.id === billId) {
        state.activeBill = serverBill;
        renderActiveBill();
        syncTableCardLocally();
      }
    });
  });

  $("btnApplyExtra").addEventListener("click", () => {
    if (!state.activeBill) return;
    state.activeBill.extra_charge_label = $("billExtraLabel").value;
    state.activeBill.extra_charge_amount = Number($("billExtraAmount").value || 0);
    recalculateBillLocally();
    renderActiveBill();
    syncTableCardLocally();
    toast("Extra charge updated.");
    const billId = state.activeBill.id;
    const payload = {
      extra_charge_label: state.activeBill.extra_charge_label,
      extra_charge_amount: state.activeBill.extra_charge_amount,
    };
    enqueueBillSync(async () => {
      const serverBill = await api(`/api/bills/${billId}`, { method: "PUT", body: JSON.stringify(payload) });
      if (state.activeBill && state.activeBill.id === billId) {
        state.activeBill = serverBill;
        renderActiveBill();
        syncTableCardLocally();
      }
    });
  });

  document.querySelectorAll(".pay-btn").forEach((pb) => {
    pb.addEventListener("click", async () => {
      if (!state.activeBill) return;
      state.activeBill.payment_mode = pb.dataset.pay;
      renderActiveBill();
      await api(`/api/bills/${state.activeBill.id}`, {
        method: "PUT",
        body: JSON.stringify({ payment_mode: pb.dataset.pay }),
      });
    });
  });

  $("btnPrintBill").addEventListener("click", async () => {
    if (!state.activeBill) return;
    await billSyncQueue;
    const res = await api(`/api/bills/${state.activeBill.id}/print`, { method: "POST" });
    state.activeBill = res.bill;
    renderActiveBill();
    await Promise.all([loadTables(), loadStaff()]);
    $("receiptPreviewText").textContent = res.receipt_text;
    $("printerDispatchStatus").textContent = `Printer status: ${res.printer.message}`;
    $("printReceiptModal").style.display = "grid";
  });

  $("btnSettleBill").addEventListener("click", async () => {
    if (!state.activeBill) return;
    await billSyncQueue;
    const mode = state.activeBill.payment_mode || "CASH";
    const settled = await api(`/api/bills/${state.activeBill.id}/settle`, {
      method: "POST",
      body: JSON.stringify({ payment_mode: mode }),
    });
    clearLocalBill(state.activeBill);
    saveSettledBillLocal(settled);
    toast(`Bill ${state.activeBill.bill_number} settled (${mode})`);
    state.activeBill = null;
    renderActiveBill();
    await Promise.all([loadTables(), loadStaff(), loadDailyReport(), loadMonthlyReport()]);
  });

  $("btnCancelBill").addEventListener("click", async () => {
    if (!state.activeBill) return;
    if (!confirm(`Void bill ${state.activeBill.bill_number}?`)) return;
    await api(`/api/bills/${state.activeBill.id}/cancel`, { method: "POST" });
    clearLocalBill(state.activeBill);
    toast("Bill voided");
    state.activeBill = null;
    renderActiveBill();
    await Promise.all([loadTables(), loadStaff()]);
  });

  $("btnReopenRecent").addEventListener("click", openRecentBillsModal);
  $("btnCloseReceipt").addEventListener("click", () => ($("printReceiptModal").style.display = "none"));
  $("btnBrowserPrint").addEventListener("click", () => window.print());
  $("btnCloseModal").addEventListener("click", () => ($("modalBackdrop").style.display = "none"));
}

async function openRecentBillsModal() {
  const bills = await api("/api/bills?limit=25");
  $("modalTitle").textContent = "Recent Bills (Load to Edit Discount & Reprint)";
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
// Management Tabs (Menu, Staff Add/Dismiss/Profile, Tables, Offers, Settings, Reports)
// ---------------------------------------------------------------------------
function renderMenuTable() {
  const q = ($("menuFilterInput").value || "").toLowerCase();
  const rows = state.menu.filter(
    (m) => !q || m.name.toLowerCase().includes(q) || (m.short_code || "").toLowerCase().includes(q)
  );
  $("menuTableBody").innerHTML = rows
    .map((m) => {
      const isLiq = m.item_type === "LIQUOR";
      return `<tr>
        <td><span class="mc-code">${m.short_code || "-"}</span></td>
        <td><strong>${m.name}</strong></td>
        <td><span class="${isLiq ? "type-pill-drink" : "type-pill-food"}">${isLiq ? "DRINK" : "FOOD"}</span></td>
        <td>${m.category}</td>
        <td><input class="inline-num" type="number" step="1" value="${m.cost_price}" data-field="cost_price" data-id="${m.id}" /></td>
        <td><input class="inline-num" type="number" step="1" value="${m.selling_price}" data-field="selling_price" data-id="${m.id}" /></td>
        <td>${isLiq ? `<input class="inline-num" type="number" step="1" value="${m.cost_60ml || 0}" data-field="cost_60ml" data-id="${m.id}" />` : "-"}</td>
        <td>${isLiq ? `<input class="inline-num" type="number" step="1" value="${m.price_60ml || 0}" data-field="price_60ml" data-id="${m.id}" />` : "-"}</td>
        <td>
          <button class="btn btn-xs btn-outline btn-save-menu" data-id="${m.id}" data-type="${m.item_type}">Save</button>
          <button class="btn btn-xs btn-danger btn-del-menu" data-id="${m.id}">Remove</button>
        </td>
      </tr>`;
    })
    .join("");

  document.querySelectorAll(".btn-save-menu").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      const payload = {
        cost_price: Number(document.querySelector(`input[data-id="${id}"][data-field="cost_price"]`).value),
        selling_price: Number(document.querySelector(`input[data-id="${id}"][data-field="selling_price"]`).value),
      };
      if (btn.dataset.type === "LIQUOR") {
        payload.cost_60ml = Number(document.querySelector(`input[data-id="${id}"][data-field="cost_60ml"]`).value);
        payload.price_60ml = Number(document.querySelector(`input[data-id="${id}"][data-field="price_60ml"]`).value);
      }
      await api(`/api/menu/${id}`, { method: "PUT", body: JSON.stringify(payload) });
      toast("Price updated!");
      await loadMenu();
    });
  });

  document.querySelectorAll(".btn-del-menu").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api(`/api/menu/${btn.dataset.id}`, { method: "DELETE" });
      toast("Item removed from menu");
      await loadMenu();
    });
  });
}

function updateGstPreview() {
  const f = Number($("setFoodGst").value || 0);
  const l = Number($("setLiquorTax").value || 0);
  const s = Number($("setServiceCharge").value || 0);
  const half = (f / 2).toFixed(2);
  $("gstAutoPreview").textContent =
    `Auto-GST: Food ${f}% (${half}% CGST + ${half}% SGST) • Liquor ${l}%` +
    (s > 0 ? ` • Service ${s}%` : "");
}

function renderStaffTable() {
  $("staffTableBody").innerHTML = state.staff
    .map(
      (s) => `<tr>
        <td><button class="staff-link" data-sid="${s.id}" title="Click for full address &amp; details">${s.name}</button></td>
        <td>${s.role}</td>
        <td>${s.phone || "-"}</td>
        <td>${s.assigned_tables || "None"}</td>
        <td><button class="btn btn-xs btn-danger btn-dismiss-staff" data-sid="${s.id}" data-name="${s.name}">Dismiss</button></td>
      </tr>`
    )
    .join("");

  document.querySelectorAll(".staff-link").forEach((btn) => {
    btn.addEventListener("click", () => openStaffDetailsModal(Number(btn.dataset.sid)));
  });

  document.querySelectorAll(".btn-dismiss-staff").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm(`Dismiss staff member ${btn.dataset.name}?`)) return;
      await api(`/api/staff/${btn.dataset.sid}`, { method: "DELETE" });
      toast(`${btn.dataset.name} dismissed`);
      await Promise.all([loadStaff(), loadTables()]);
    });
  });
}

function openStaffDetailsModal(staffId) {
  const s = state.staff.find((x) => x.id === staffId);
  if (!s) return;
  $("modalTitle").textContent = `Staff Profile — ${s.name}`;
  $("modalBody").innerHTML = `
    <div class="staff-card-box">
      <div><strong>Role:</strong> ${s.role}</div>
      <div><strong>Phone Number:</strong> ${s.phone || "Not provided"}</div>
      <div><strong>Full Address:</strong> ${s.address || "Not provided"}</div>
      <div><strong>Handling Tables:</strong> ${s.assigned_tables || "None"}</div>
    </div>
    <form id="editStaffForm" class="form-stack" style="margin-top:12px;">
      <div class="form-row-2">
        <label>Update Phone <input name="phone" value="${s.phone || ""}" /></label>
        <label>Role <input name="role" value="${s.role}" /></label>
      </div>
      <label>Update Address <input name="address" value="${s.address || ""}" placeholder="House no, street, area" /></label>
      <div class="row-gap" style="justify-content:space-between;">
        <button type="submit" class="btn btn-primary">Save Details</button>
        <button type="button" class="btn btn-danger" id="btnModalDismissStaff">Dismiss Staff</button>
      </div>
    </form>`;
  $("modalBackdrop").style.display = "grid";

  $("editStaffForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    await api(`/api/staff/${s.id}`, {
      method: "PUT",
      body: JSON.stringify({
        phone: fd.get("phone"),
        role: fd.get("role"),
        address: fd.get("address"),
      }),
    });
    $("modalBackdrop").style.display = "none";
    toast("Staff details updated!");
    await loadStaff();
  });

  $("btnModalDismissStaff").addEventListener("click", async () => {
    if (!confirm(`Dismiss ${s.name}?`)) return;
    await api(`/api/staff/${s.id}`, { method: "DELETE" });
    $("modalBackdrop").style.display = "none";
    toast(`${s.name} dismissed`);
    await Promise.all([loadStaff(), loadTables()]);
  });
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
        <td><button class="btn btn-xs btn-danger btn-del-table" data-tid="${t.id}" data-name="${t.name}">Delete</button></td>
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

  document.querySelectorAll(".btn-del-table").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm(`Delete table ${btn.dataset.name}?`)) return;
      await api(`/api/tables/${btn.dataset.tid}`, { method: "DELETE" });
      toast(`Table ${btn.dataset.name} deleted`);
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
        <td class="row-gap">
          <button class="btn btn-xs ${o.is_active ? "btn-success" : "btn-ghost"} toggle-offer" data-oid="${o.id}" data-active="${o.is_active}">
            ${o.is_active ? "ON" : "OFF"}
          </button>
          <button class="btn btn-xs btn-danger del-offer" data-oid="${o.id}" data-name="${o.name}">Delete</button>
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

  document.querySelectorAll(".del-offer").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm(`Delete offer "${btn.dataset.name}"?`)) return;
      await api(`/api/offers/${btn.dataset.oid}`, { method: "DELETE" });
      toast("Offer deleted");
      await loadOffers();
    });
  });
}

async function loadDailyReport() {
  const dt = $("reportDateInput").value || todayLocal();
  const data = await api(`/api/reports/daily?date=${dt}`);
  const s = data.summary;

  // On serverless (Vercel), if local settledBills has bills for `dt` not counted in server summary, merge them
  const localForDay = state.settledBills.filter((b) => (b.settled_date || "").slice(0, 10) === dt);
  if (s.bill_count === 0 && localForDay.length > 0) {
    s.bill_count = localForDay.length;
    s.net_revenue = localForDay.reduce((a, b) => a + Number(b.grand_total || 0), 0);
    s.total_tax = localForDay.reduce((a, b) => a + Number(b.total_tax || 0), 0);
    s.total_discounts = localForDay.reduce((a, b) => a + Number(b.offer_discount || 0) + Number(b.discount_amount || 0), 0);
    s.total_cogs = localForDay.reduce((a, b) => a + Number(b.total_cost || 0), 0);
    s.estimated_profit = s.net_revenue - s.total_tax - s.total_cogs;

    const staffMap = new Map();
    const itemMap = new Map();
    for (const b of localForDay) {
      const sn = b.staff_name || "Unassigned";
      const cur = staffMap.get(sn) || { staff_name: sn, bills_handled: 0, total_sales: 0 };
      cur.bills_handled += 1;
      cur.total_sales += Number(b.grand_total || 0);
      staffMap.set(sn, cur);
      for (const it of b.items || []) {
        const ic = itemMap.get(it.item_name) || { item_name: it.item_name, qty_sold: 0, revenue: 0 };
        ic.qty_sold += Number(it.qty || 0);
        ic.revenue += Number(it.line_total || it.line_subtotal || 0);
        itemMap.set(it.item_name, ic);
      }
    }
    data.staff_performance = Array.from(staffMap.values());
    data.top_items = Array.from(itemMap.values()).sort((a, b) => b.qty_sold - a.qty_sold);
  }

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
  const m = $("reportMonthInput").value || todayLocal().slice(0, 7);
  const fromD = $("reportFromDate").value;
  const toD = $("reportToDate").value;
  const qs = fromD && toD ? `month=${m}&start_date=${fromD}&end_date=${toD}` : `month=${m}`;
  const data = await api(`/api/reports/monthly?${qs}`);
  state.lastMonthlyData = data;
  const s = data.summary;
  $("monthlyKpis").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Total Collected</div><div class="kpi-val">${money(s.total_collected)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Sales (Ex-Tax)</div><div class="kpi-val">${money(s.net_sales_ex_tax)}</div></div>
    <div class="kpi-card"><div class="kpi-label">COGS (Cost Sold)</div><div class="kpi-val">${money(s.total_cogs)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Op. Expenses</div><div class="kpi-val">${money(s.operating_expenses)}</div></div>
  `;
  const pnl = s.net_profit_loss;
  const cls = pnl >= 0 ? "profit" : "loss";
  const label = pnl >= 0 ? "NET PROFIT" : "NET LOSS";
  $("monthlyPnlBanner").className = `pnl-banner ${cls}`;
  $("monthlyPnlBanner").innerHTML = `<span>${label} (${data.period || m})</span><span>${money(pnl)}</span>`;

  $("monthlyDailyTrendBody").innerHTML = (data.daily_trend || []).length
    ? data.daily_trend
        .map(
          (d) => `<tr>
            <td>${d.day}</td>
            <td>${d.bills}</td>
            <td>${money(d.discounts)}</td>
            <td>${money(d.tax)}</td>
            <td><strong>${money(d.revenue)}</strong></td>
            <td>${money(d.cogs)}</td>
          </tr>`
        )
        .join("")
    : `<tr><td colspan="6" class="muted">No sales in selected date range</td></tr>`;
}

function exportMonthlyCsv() {
  const data = state.lastMonthlyData;
  if (!data) return;
  const rows = [
    ["Period", data.period || data.month],
    ["Total Collected", data.summary.total_collected],
    ["Net Sales (Ex-Tax)", data.summary.net_sales_ex_tax],
    ["COGS", data.summary.total_cogs],
    ["Operating Expenses", data.summary.operating_expenses],
    ["Net Profit / Loss", data.summary.net_profit_loss],
    [],
    ["Date", "Bills", "Discounts", "Tax", "Revenue", "COGS"],
    ...(data.daily_trend || []).map((d) => [d.day, d.bills, d.discounts, d.tax, d.revenue, d.cogs]),
  ];
  const csv = rows.map((r) => r.join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `CopperBar_Report_${data.period || data.month}.csv`;
  a.click();
}

function setupManagementEvents() {
  $("menuFilterInput").addEventListener("input", renderMenuTable);

  ["setFoodGst", "setLiquorTax", "setServiceCharge"].forEach((id) => {
    $(id).addEventListener("input", updateGstPreview);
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
    toast("GST & Printer settings saved! Open bills updated automatically.");
    await loadSettings();
    if (state.activeBill && state.activeBill.status === "OPEN") {
      state.activeBill = await api(`/api/bills/${state.activeBill.id}`);
      renderActiveBill();
    }
  });

  $("btnClearAllTables").addEventListener("click", async () => {
    if (!confirm("Delete ALL tables so you can add your own custom tables?")) return;
    await api("/api/tables", { method: "DELETE" });
    toast("All tables cleared. Add your custom tables now!");
    await Promise.all([loadTables(), loadStaff()]);
  });

  $("reportMonthInput").addEventListener("change", () => {
    const m = $("reportMonthInput").value;
    if (!m) return;
    const [y, mo] = m.split("-").map(Number);
    const lastDay = new Date(y, mo, 0).getDate();
    $("reportFromDate").value = `${m}-01`;
    $("reportToDate").value = `${m}-${String(lastDay).padStart(2, "0")}`;
    loadMonthlyReport();
  });

  $("btnLoadDaily").addEventListener("click", loadDailyReport);
  $("btnLoadMonthly").addEventListener("click", loadMonthlyReport);
  $("btnExportMonthlyCsv").addEventListener("click", exportMonthlyCsv);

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

  $("btnOpenAddMenu").addEventListener("click", () => {
    $("modalTitle").textContent = "Add Food / Drink Item";
    $("modalBody").innerHTML = `<form id="addMenuForm" class="form-stack">
      <label>Item Name <input name="name" required placeholder="e.g. Paneer Tikka / Chivas Regal" /></label>
      <div class="form-row-2">
        <label>Short Code (Fast Search) <input name="short_code" placeholder="PT / CR" /></label>
        <label>Type <select name="item_type" id="newItemType"><option value="FOOD">FOOD</option><option value="LIQUOR">DRINK (30ml/60ml)</option></select></label>
      </div>
      <div class="form-row-2">
        <label>Category <input name="category" required placeholder="Starters / Whisky / Beer" /></label>
        <label>Cost Price (30ml/Unit ₹) <input name="cost_price" type="number" step="0.5" required value="60" /></label>
      </div>
      <div class="form-row-2">
        <label>Selling Price (30ml/Unit ₹) <input name="selling_price" type="number" step="0.5" required value="180" /></label>
        <label>Selling Price 60ml (Drinks ₹) <input name="price_60ml" type="number" step="0.5" value="0" /></label>
      </div>
      <button type="submit" class="btn btn-primary">Save Item</button>
    </form>`;
    $("modalBackdrop").style.display = "grid";
    $("addMenuForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const cp = Number(fd.get("cost_price"));
      await api("/api/menu", {
        method: "POST",
        body: JSON.stringify({
          name: fd.get("name"),
          short_code: fd.get("short_code"),
          item_type: fd.get("item_type"),
          category: fd.get("category"),
          cost_price: cp,
          selling_price: Number(fd.get("selling_price")),
          cost_60ml: fd.get("item_type") === "LIQUOR" ? cp * 2 : 0,
          price_60ml: Number(fd.get("price_60ml") || 0),
        }),
      });
      $("modalBackdrop").style.display = "none";
      toast("Menu item added!");
      await loadMenu();
    });
  });

  $("btnAddStaffModal").addEventListener("click", () => {
    $("modalTitle").textContent = "Add Staff Member";
    $("modalBody").innerHTML = `<form id="addStaffForm" class="form-stack">
      <label>Full Name <input name="name" required /></label>
      <div class="form-row-2">
        <label>Role <select name="role"><option>Waiter</option><option>Bartender</option><option>Cashier / Manager</option></select></label>
        <label>Phone Number <input name="phone" placeholder="98100..." /></label>
      </div>
      <label>Full Address <input name="address" placeholder="House no, street, city" /></label>
      <button type="submit" class="btn btn-primary">Add Staff</button>
    </form>`;
    $("modalBackdrop").style.display = "grid";
    $("addStaffForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await api("/api/staff", {
        method: "POST",
        body: JSON.stringify({
          name: fd.get("name"),
          role: fd.get("role"),
          phone: fd.get("phone"),
          address: fd.get("address"),
        }),
      });
      $("modalBackdrop").style.display = "none";
      toast("Staff added!");
      await loadStaff();
    });
  });

  $("btnAddTableModal").addEventListener("click", () => {
    $("modalTitle").textContent = "Add Table";
    $("modalBody").innerHTML = `<form id="addTableForm" class="form-stack">
      <label>Table Name <input name="name" required placeholder="e.g. T5 or Roof-1" /></label>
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
