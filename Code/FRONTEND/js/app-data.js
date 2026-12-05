const pad = n => String(n).padStart(2, "0");
const todayStr = () => {
  const d = new Date();
  return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
};
const hhmm = ts => {
  const d = new Date(ts);
  return pad(d.getHours()) + ":" + pad(d.getMinutes());
};
const GRACE_MS = CONFIG.GRACE_MINUTES * 60000;
const CAMPUS_PLACES = ["Library", "Cafeteria", "Main Gate", "Administration Block", "Auditorium", "Sports Complex", "Mosque", "Hostel", "Parking Area", "Classroom Block", "Bus Stop"];
const ITEM_CATS = ["Electronics", "Documents", "Personal", "Accessories", "Clothing", "Books & Stationery", "Other"];
const DATA = { resources: [], bookings: [], items: [], claims: [] };
const DIR = {};

const resName = id => {
  const r = DATA.resources.find(x => x.id == id);
  return r ? r.name + " (" + r.lab.replace(/^.*Lab /, "Lab ") + ")" : "Unknown resource";
};
const itemTitle = id => (DATA.items.find(i => i.id == id) || {}).title || "Unknown";
const person = (userId, snap) => {
  const p = DIR[String(userId)] || snap || {};
  return { name: p.name || "Unknown student", rollNo: p.rollNo || "—", email: p.email || "—", department: p.department || "—" };
};
const bookingState = (booking, now = Date.now()) => {
  if (["Cancelled", "Completed", "Unverified"].includes(booking.status)) return booking.status;
  if (now > booking.endTs) return booking.status === "Confirmed" ? "Completed" : "Unverified";
  if (booking.status === "Reserved" && now > Math.min(booking.graceEndTs, booking.endTs)) return "Unverified";
  return booking.status;
};
const isActive = (booking, now) => ["Reserved", "Confirmed"].includes(bookingState(booking, now));
const syncResourceStatus = (now = Date.now()) => DATA.resources.forEach(resource => {
  if (resource.maintenance) {
    resource.status = "Under Maintenance";
    return;
  }
  const active = DATA.bookings.filter(booking => booking.res == resource.id && isActive(booking, now));
  resource.status = active.some(booking =>
    booking.status === "Confirmed" && booking.startTs <= now && now <= booking.endTs
  ) ? "In use" : active.length ? "Booked" : "Available";
});
const activeSlots = (resId, now) => DATA.bookings
  .filter(booking => booking.res == resId && isActive(booking, now))
  .sort((a, b) => a.startTs - b.startTs);
const snapshot = () => JSON.stringify([DATA.bookings, DATA.items, DATA.claims, DATA.resources.map(r => !!r.maintenance)]);
const bad = (message, field) => ({ ok: false, message, field });

function applyState(state) {
  DATA.resources = state.resources || [];
  DATA.bookings = (state.bookings || []).map(booking => {
    const startTs = new Date(booking.date + "T" + booking.start).getTime();
    const endTs = new Date(booking.date + "T" + booking.end).getTime();
    return {
      ...booking,
      startTs,
      endTs,
      graceEndTs: startTs + GRACE_MS,
      verifiedAt: booking.verifiedAt ? new Date(booking.verifiedAt).getTime() : null,
      createdAt: new Date(booking.createdAt).getTime(),
    };
  });
  DATA.items = state.items || [];
  DATA.claims = state.claims || [];
  [...DATA.bookings, ...DATA.claims].forEach(record => {
    if (record.userId != null && record.snap) DIR[String(record.userId)] = record.snap;
  });
  syncResourceStatus();
}

async function action(callback) {
  try {
    return await callback();
  } catch (error) {
    if (error.status && error.status < 500) return bad(error.message, Object.keys(error.fields || {})[0]);
    throw error;
  }
}

const Store = {
  async load() {
    applyState(await api.get("/state"));
  },
  async refresh() {
    await this.load();
  },
  async book({ res, date, start, end }) {
    return action(async () => {
      const result = await api.post("/bookings", { res, date, start, end });
      await this.refresh();
      return { ok: true, booking: DATA.bookings.find(booking => booking.id === result.id) };
    });
  },
  async cancel(id) {
    return action(async () => {
      await api.post("/bookings/" + encodeURIComponent(id) + "/cancel");
      await this.refresh();
      return { ok: true };
    });
  },
  async verify(id) {
    return action(async () => {
      await api.post("/bookings/" + encodeURIComponent(id) + "/verify");
      await this.refresh();
      return { ok: true };
    });
  },
  async setMaintenance(resId, flag) {
    return action(async () => {
      const result = await api.put("/resources/" + encodeURIComponent(resId) + "/maintenance", { maintenance: !!flag });
      await this.refresh();
      return result;
    });
  },
  async addItem(form) {
    return action(async () => {
      await api.post("/items", form);
      await this.refresh();
      return { ok: true };
    });
  },
  async addClaim(itemId, proof) {
    return action(async () => {
      await api.post("/items/" + encodeURIComponent(itemId) + "/claims", { proof });
      await this.refresh();
      return { ok: true };
    });
  },
  async decideClaim(id, decision) {
    return action(async () => {
      await api.post("/claims/" + encodeURIComponent(id) + "/decision", { decision });
      await this.refresh();
      return { ok: true };
    });
  },
  async sweepNow() {
    const result = await api.post("/sweep");
    await this.refresh();
    return result.changed;
  },
};

function utilization(now = new Date()) {
  const year = now.getFullYear(), month = now.getMonth();
  const days = new Date(year, month + 1, 0).getDate();
  let weekdays = 0;
  for (let d = 1; d <= days; d++) {
    const weekday = new Date(year, month, d).getDay();
    if (weekday && weekday !== 6) weekdays++;
  }
  const labs = [...new Set(DATA.resources.map(resource => resource.lab))];
  return labs.map(lab => {
    const ids = DATA.resources.filter(resource => resource.lab === lab).map(resource => resource.id);
    const hours = DATA.bookings
      .filter(booking => ids.includes(booking.res) &&
        ["Reserved", "Confirmed", "Completed"].includes(bookingState(booking)) &&
        new Date(booking.startTs).getFullYear() === year &&
        new Date(booking.startTs).getMonth() === month)
      .reduce((sum, booking) => sum + (booking.endTs - booking.startTs) / 36e5, 0);
    const capacity = ids.length * 8 * weekdays;
    return {
      lab, hrs: Math.round(hours * 10) / 10, cap: capacity,
      pct: capacity ? Math.min(100, Math.round(1000 * hours / capacity) / 10) : 0,
    };
  });
}
