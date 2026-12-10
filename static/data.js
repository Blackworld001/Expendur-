const seed = {
  expenses: Array.from({ length: 30 }, (_, i) => ({
    id: `EXP-${1001 + i}`,
    title: [
      "Client travel",
      "Office supplies",
      "Team lunch",
      "Software subscription",
      "Hotel stay",
    ][i % 5],
    merchant: [
      "Metro Transit",
      "Paper House",
      "Cafe Studio",
      "Cloud Tools",
      "City Hotel",
    ][i % 5],
    amount: 850 + i * 175,
    date: `2026-12-${String((i % 6) + 1).padStart(2, "0")}`,
    category: ["Travel", "Office", "Meals", "Software", "Accommodation"][i % 5],
    employee: "Demo Employee",
    status: [
      "Pending manager review",
      "Pending finance review",
      "Approved",
      "Reimbursed",
      "Draft",
      "Information required",
    ][i % 6],
    risk: (i * 17) % 100,
    notes: "",
  })),
  employees: Array.from({ length: 20 }, (_, i) => ({
    id: `EMP-${i + 1}`,
    name: `Demo Employee ${i + 1}`,
    email: `demo${i + 1}@example.test`,
    department: ["Engineering", "Finance", "Operations", "Sales", "HR"][i % 5],
    status: "Active",
  })),
  departments: ["Engineering", "Finance", "Operations", "Sales", "HR"].map(
    (name, i) => ({ id: `DEP-${i + 1}`, name, status: "Active" }),
  ),
  categories: [
    "Travel",
    "Office",
    "Meals",
    "Software",
    "Accommodation",
    "Training",
    "Fuel",
    "Internet",
    "Equipment",
    "Other",
  ].map((name, i) => ({ id: `CAT-${i + 1}`, name, status: "Active" })),
  policies: ["Travel", "Meals", "Office", "Software", "Accommodation"].map(
    (name, i) => ({
      id: `POL-${i + 1}`,
      name,
      limit: 1500 + i * 1000,
      status: "Active",
    }),
  ),
  investigations: [
    { id: "CASE-01", name: "Potential duplicate receipt", status: "Open" },
    { id: "CASE-02", name: "Amount discrepancy", status: "Assigned" },
  ],
  logs: [],
};
let db;
try {
  db =
    JSON.parse(localStorage.getItem("expendur-v2-demo")) ||
    structuredClone(seed);
} catch {
  db = structuredClone(seed);
}
function save() {
  localStorage.setItem("expendur-v2-demo", JSON.stringify(db));
}
function log(action, id) {
  db.logs.unshift({
    id: Date.now(),
    name: action,
    reference: id,
    date: new Date().toLocaleString(),
    status: role,
  });
  save();
}
