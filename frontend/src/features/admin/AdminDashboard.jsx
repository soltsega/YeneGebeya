import { useEffect, useState } from "react";
import { Badge, Button, EmptyState, FormField, Modal } from "../../ui";
import {
  addAdminCategory,
  dismissAdminReport,
  getAdminReport,
  listAdminActions,
  listAdminCategories,
  listAdminReports,
  listAdminUsers,
  reinstateAdminUser,
  removeReportedContent,
  suspendAdminUser,
  updateAdminCategory,
} from "./api";
import "./admin.css";

const TABS = [
  { id: "reports", label: "Reports" },
  { id: "users", label: "Users" },
  { id: "categories", label: "Categories" },
  { id: "actions", label: "Audit log" },
];

const STATUS_BADGE = {
  open: "exchange",
  resolved: "success",
  dismissed: "default",
  active: "success",
  suspended: "danger",
};

export function AdminDashboard({ onCategoriesChanged }) {
  const [tab, setTab] = useState("reports");
  const [banner, setBanner] = useState("");

  // Reports state
  const [reportStatus, setReportStatus] = useState("open");
  const [reports, setReports] = useState([]);
  const [loadingReports, setLoadingReports] = useState(true);
  const [selectedReport, setSelectedReport] = useState(null);
  const [modReason, setModReason] = useState("");
  const [acting, setActing] = useState(false);

  // Users state
  const [userQuery, setUserQuery] = useState("");
  const [userStatus, setUserStatus] = useState("");
  const [users, setUsers] = useState([]);
  const [loadingUsers, setLoadingUsers] = useState(false);
  const [suspendTarget, setSuspendTarget] = useState(null);
  const [suspendReason, setSuspendReason] = useState("");

  // Categories state
  const [categories, setCategories] = useState([]);
  const [newCategory, setNewCategory] = useState("");
  const [editingCatId, setEditingCatId] = useState(null);
  const [editingCatName, setEditingCatName] = useState("");

  // Audit log state
  const [actions, setActions] = useState([]);
  const [loadingActions, setLoadingActions] = useState(false);

  useEffect(() => {
    if (tab !== "reports") return;
    let active = true;
    listAdminReports({ status: reportStatus || undefined, page_size: 30 })
      .then((res) => {
        if (active) setReports(res.items ?? []);
      })
      .catch((err) => {
        if (active) setBanner(err.message || "Failed to load reports.");
      })
      .finally(() => {
        if (active) setLoadingReports(false);
      });
    return () => {
      active = false;
    };
  }, [tab, reportStatus]);

  useEffect(() => {
    if (tab !== "users") return;
    let active = true;
    listAdminUsers({ q: userQuery || undefined, status: userStatus || undefined, page_size: 30 })
      .then((res) => {
        if (active) setUsers(res.items ?? []);
      })
      .catch((err) => {
        if (active) setBanner(err.message || "Failed to load users.");
      })
      .finally(() => {
        if (active) setLoadingUsers(false);
      });
    return () => {
      active = false;
    };
  }, [tab, userQuery, userStatus]);

  useEffect(() => {
    if (tab !== "categories") return;
    let active = true;
    listAdminCategories()
      .then((items) => {
        if (active) setCategories(items ?? []);
      })
      .catch((err) => {
        if (active) setBanner(err.message || "Failed to load categories.");
      });
    return () => {
      active = false;
    };
  }, [tab]);

  useEffect(() => {
    if (tab !== "actions") return;
    let active = true;
    listAdminActions({ page_size: 30 })
      .then((res) => {
        if (active) setActions(res.items ?? []);
      })
      .catch((err) => {
        if (active) setBanner(err.message || "Failed to load audit log.");
      })
      .finally(() => {
        if (active) setLoadingActions(false);
      });
    return () => {
      active = false;
    };
  }, [tab]);

  async function openReportDetail(reportId) {
    try {
      const detail = await getAdminReport(reportId);
      setSelectedReport(detail);
      setModReason("");
    } catch (err) {
      setBanner(err.message || "Could not load report details.");
    }
  }

  async function handleRemoveContent() {
    if (!selectedReport || !modReason.trim()) {
      setBanner("Please provide a reason for removing content.");
      return;
    }
    setActing(true);
    try {
      const updated = await removeReportedContent(selectedReport.id, modReason.trim());
      setReports((prev) =>
        prev
          .map((r) => (r.id === updated.id ? updated : r))
          .filter((r) => !reportStatus || r.status === reportStatus),
      );
      setSelectedReport(null);
      setBanner("Content removed and report resolved.");
    } catch (err) {
      setBanner(err.message || "Failed to remove content.");
    } finally {
      setActing(false);
    }
  }

  async function handleDismissReport() {
    if (!selectedReport) return;
    setActing(true);
    try {
      const updated = await dismissAdminReport(selectedReport.id);
      setReports((prev) =>
        prev
          .map((r) => (r.id === updated.id ? updated : r))
          .filter((r) => !reportStatus || r.status === reportStatus),
      );
      setSelectedReport(null);
      setBanner("Report dismissed.");
    } catch (err) {
      setBanner(err.message || "Failed to dismiss report.");
    } finally {
      setActing(false);
    }
  }

  async function handleSuspendOwnerFromReport() {
    if (!selectedReport?.target_preview?.owner || !modReason.trim()) {
      setBanner("Enter a suspension reason first.");
      return;
    }
    setActing(true);
    try {
      await suspendAdminUser(selectedReport.target_preview.owner.id, {
        reason: modReason.trim(),
        report_id: selectedReport.id,
      });
      setReports((prev) =>
        prev.filter((r) => r.id !== selectedReport.id || !reportStatus || reportStatus === "resolved"),
      );
      setSelectedReport(null);
      setBanner("User suspended and report resolved.");
    } catch (err) {
      setBanner(err.message || "Failed to suspend user.");
    } finally {
      setActing(false);
    }
  }

  async function handleSuspendUser(e) {
    e.preventDefault();
    if (!suspendTarget || !suspendReason.trim()) return;
    setActing(true);
    try {
      const updated = await suspendAdminUser(suspendTarget.id, {
        reason: suspendReason.trim(),
      });
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      setSuspendTarget(null);
      setSuspendReason("");
      setBanner("User suspended.");
    } catch (err) {
      setBanner(err.message || "Failed to suspend user.");
    } finally {
      setActing(false);
    }
  }

  async function handleReinstateUser(userId) {
    try {
      const updated = await reinstateAdminUser(userId);
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      setBanner("User reinstated.");
    } catch (err) {
      setBanner(err.message || "Failed to reinstate user.");
    }
  }

  async function handleAddCategory(e) {
    e.preventDefault();
    if (!newCategory.trim()) return;
    try {
      const created = await addAdminCategory(newCategory.trim());
      setCategories((prev) => [...prev, created]);
      setNewCategory("");
      onCategoriesChanged?.();
      setBanner("Category added.");
    } catch (err) {
      setBanner(err.message || "Failed to add category.");
    }
  }

  async function handleToggleCategory(cat) {
    try {
      const updated = await updateAdminCategory(cat.id, {
        name: cat.name,
        is_active: !cat.is_active,
      });
      setCategories((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      onCategoriesChanged?.();
    } catch (err) {
      setBanner(err.message || "Failed to update category.");
    }
  }

  async function handleSaveCategoryName(cat) {
    if (!editingCatName.trim()) return;
    try {
      const updated = await updateAdminCategory(cat.id, {
        name: editingCatName.trim(),
        is_active: cat.is_active,
      });
      setCategories((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      setEditingCatId(null);
      onCategoriesChanged?.();
      setBanner("Category renamed.");
    } catch (err) {
      setBanner(err.message || "Failed to rename category.");
    }
  }

  return (
    <div className="yg-admin-page">
      <div className="yg-admin-header">
        <h1>Admin moderation console</h1>
        <div className="yg-admin-tabs" role="tablist">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={tab === t.id}
              className={`yg-admin-tab ${tab === t.id ? "is-active" : ""}`}
              onClick={() => setTab(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {banner ? (
        <div role="status" className="yg-admin-row" style={{ padding: "10px 14px" }}>
          <span>{banner}</span>
          <Button size="small" variant="secondary" onClick={() => setBanner("")}>
            Dismiss
          </Button>
        </div>
      ) : null}

      {tab === "reports" ? (
        <>
          <div className="yg-admin-toolbar">
            <FormField
              label="Status"
              id="admin-report-status"
              type="select"
              value={reportStatus}
              onChange={(e) => {
                setLoadingReports(true);
                setReportStatus(e.target.value);
              }}
              options={[
                { value: "open", label: "Open" },
                { value: "resolved", label: "Resolved" },
                { value: "dismissed", label: "Dismissed" },
                { value: "", label: "All" },
              ]}
            />
          </div>
          {loadingReports ? (
            <p>Loading reports…</p>
          ) : reports.length === 0 ? (
            <EmptyState
              title="No reports in this queue"
              description="Everything looks clean here."
            />
          ) : (
            <div className="yg-admin-list">
              {reports.map((report) => (
                <div key={report.id} className="yg-admin-row">
                  <div className="yg-admin-row-main">
                    <div className="yg-admin-row-meta">
                      <Badge variant={STATUS_BADGE[report.status] || "default"}>
                        {report.status}
                      </Badge>
                      <strong>
                        {report.target_type} #{report.target_id}
                      </strong>
                      <span>· Reason: {report.reason}</span>
                      <span>· By {report.reporter?.display_name}</span>
                    </div>
                    {report.details ? <p style={{ margin: 0 }}>{report.details}</p> : null}
                  </div>
                  <Button
                    size="small"
                    variant="secondary"
                    onClick={() => openReportDetail(report.id)}
                  >
                    Review
                  </Button>
                </div>
              ))}
            </div>
          )}
        </>
      ) : null}

      {tab === "users" ? (
        <>
          <div className="yg-admin-toolbar">
            <FormField
              label="Search users"
              id="admin-user-search"
              placeholder="Name or email…"
              value={userQuery}
              onChange={(e) => {
                setLoadingUsers(true);
                setUserQuery(e.target.value);
              }}
            />
            <FormField
              label="Account status"
              id="admin-user-status"
              type="select"
              value={userStatus}
              onChange={(e) => {
                setLoadingUsers(true);
                setUserStatus(e.target.value);
              }}
              options={[
                { value: "", label: "All" },
                { value: "active", label: "Active" },
                { value: "suspended", label: "Suspended" },
              ]}
            />
          </div>
          {loadingUsers ? (
            <p>Loading users…</p>
          ) : users.length === 0 ? (
            <EmptyState title="No matching users" description="Try another search term." />
          ) : (
            <div className="yg-admin-list">
              {users.map((u) => (
                <div key={u.id} className="yg-admin-row">
                  <div className="yg-admin-row-main">
                    <div className="yg-admin-row-meta">
                      <strong>{u.display_name}</strong>
                      <span>{u.email}</span>
                      <Badge variant={STATUS_BADGE[u.status] || "default"}>{u.status}</Badge>
                    </div>
                    {u.suspension_reason ? (
                      <span className="yg-admin-row-meta">
                        Suspension reason: {u.suspension_reason}
                      </span>
                    ) : null}
                  </div>
                  {u.status === "active" ? (
                    <Button
                      size="small"
                      variant="danger"
                      onClick={() => {
                        setSuspendTarget(u);
                        setSuspendReason("");
                      }}
                    >
                      Suspend
                    </Button>
                  ) : (
                    <Button
                      size="small"
                      variant="secondary"
                      onClick={() => handleReinstateUser(u.id)}
                    >
                      Reinstate
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}
        </>
      ) : null}

      {tab === "categories" ? (
        <>
          <form className="yg-admin-toolbar" onSubmit={handleAddCategory}>
            <FormField
              label="New category"
              id="admin-new-cat"
              placeholder="e.g. Sports & Outdoors"
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value)}
              minLength={2}
              maxLength={40}
            />
            <Button type="submit">Add category</Button>
          </form>
          <div className="yg-admin-list">
            {categories.map((cat) => (
              <div key={cat.id} className="yg-admin-row">
                <div className="yg-admin-row-main">
                  {editingCatId === cat.id ? (
                    <div className="yg-admin-actions-bar">
                      <input
                        aria-label="Category name"
                        value={editingCatName}
                        onChange={(e) => setEditingCatName(e.target.value)}
                      />
                      <Button size="small" onClick={() => handleSaveCategoryName(cat)}>
                        Save
                      </Button>
                      <Button size="small" variant="secondary" onClick={() => setEditingCatId(null)}>
                        Cancel
                      </Button>
                    </div>
                  ) : (
                    <div className="yg-admin-row-meta">
                      <strong>{cat.name}</strong>
                      <Badge variant={cat.is_active ? "success" : "default"}>
                        {cat.is_active ? "Active" : "Inactive"}
                      </Badge>
                    </div>
                  )}
                </div>
                <div className="yg-admin-actions-bar">
                  <Button
                    size="small"
                    variant="secondary"
                    onClick={() => {
                      setEditingCatId(cat.id);
                      setEditingCatName(cat.name);
                    }}
                  >
                    Rename
                  </Button>
                  <Button
                    size="small"
                    variant="secondary"
                    onClick={() => handleToggleCategory(cat)}
                  >
                    {cat.is_active ? "Deactivate" : "Activate"}
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </>
      ) : null}

      {tab === "actions" ? (
        loadingActions ? (
          <p>Loading audit log…</p>
        ) : actions.length === 0 ? (
          <EmptyState
            title="No admin actions recorded yet"
            description="Moderation actions will appear here."
          />
        ) : (
          <div className="yg-admin-list">
            {actions.map((act) => (
              <div key={act.id} className="yg-admin-row">
                <div className="yg-admin-row-main">
                  <div className="yg-admin-row-meta">
                    <Badge variant="sale">{act.action}</Badge>
                    <strong>
                      {act.target_type} #{act.target_id}
                    </strong>
                    <span>by {act.admin?.display_name}</span>
                  </div>
                  {act.reason ? (
                    <span className="yg-admin-row-meta">Reason: {act.reason}</span>
                  ) : null}
                </div>
              </div>
            ))}
          </div>
        )
      ) : null}

      <Modal
        open={Boolean(selectedReport)}
        onClose={() => !acting && setSelectedReport(null)}
        title={
          selectedReport
            ? `Report #${selectedReport.id} (${selectedReport.target_type})`
            : "Report details"
        }
      >
        {selectedReport ? (
          <div className="yg-report-form">
            <div className="yg-admin-preview">
              {selectedReport.target_preview?.thumb_url ? (
                <img
                  src={selectedReport.target_preview.thumb_url}
                  alt={selectedReport.target_preview.title}
                />
              ) : null}
              <div>
                <strong>{selectedReport.target_preview?.title}</strong>
                <p style={{ margin: "4px 0" }}>{selectedReport.target_preview?.summary}</p>
                {selectedReport.target_preview?.owner ? (
                  <span className="yg-admin-row-meta">
                    Owner: {selectedReport.target_preview.owner.display_name}
                  </span>
                ) : null}
              </div>
            </div>

            <div className="yg-admin-row-meta">
              <span>Earlier reports on target: {selectedReport.earlier_reports_on_target}</span>
              <span>· Status: {selectedReport.status}</span>
            </div>

            {selectedReport.status === "open" ? (
              <>
                <FormField
                  label="Moderation reason"
                  id="admin-mod-reason"
                  value={modReason}
                  onChange={(e) => setModReason(e.target.value)}
                  placeholder="Required when removing content or suspending a user"
                />
                <div className="yg-admin-actions-bar">
                  {selectedReport.target_type !== "user" ? (
                    <Button variant="danger" disabled={acting} onClick={handleRemoveContent}>
                      Remove content
                    </Button>
                  ) : null}
                  {selectedReport.target_preview?.owner ? (
                    <Button
                      variant="danger"
                      disabled={acting}
                      onClick={handleSuspendOwnerFromReport}
                    >
                      Suspend owner
                    </Button>
                  ) : null}
                  <Button variant="secondary" disabled={acting} onClick={handleDismissReport}>
                    Dismiss report
                  </Button>
                </div>
              </>
            ) : null}
          </div>
        ) : null}
      </Modal>

      <Modal
        open={Boolean(suspendTarget)}
        onClose={() => !acting && setSuspendTarget(null)}
        title={`Suspend ${suspendTarget?.display_name || "user"}`}
      >
        <form className="yg-report-form" onSubmit={handleSuspendUser}>
          <FormField
            label="Suspension reason"
            id="admin-suspend-reason"
            value={suspendReason}
            onChange={(e) => setSuspendReason(e.target.value)}
            required
          />
          <div className="yg-admin-actions-bar">
            <Button type="button" variant="secondary" onClick={() => setSuspendTarget(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="danger" disabled={acting}>
              Confirm suspend
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
