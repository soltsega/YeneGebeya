import { useEffect, useRef, useState } from "react";
import { Badge, Button, EmptyState, FormField } from "../../ui";
import {
  changePassword,
  getMe,
  getPublicUser,
  updateMe,
  uploadMyPhoto,
} from "./api";
import "./users.css";

function formatDate(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
    });
  } catch {
    return "";
  }
}

export function ProfilePage({
  userId = null,
  currentUser = null,
  areas = [],
  onUserUpdated,
  onNavigate,
  onBack,
  renderReportButton,
}) {
  const isOwnProfile = !userId || (currentUser && Number(userId) === Number(currentUser.id));

  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [statusMessage, setStatusMessage] = useState(null);

  const [displayName, setDisplayName] = useState("");
  const [areaId, setAreaId] = useState("");
  const [bio, setBio] = useState("");
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [savingPassword, setSavingPassword] = useState(false);
  const [uploadingPhoto, setUploadingPhoto] = useState(false);

  const fileInputRef = useRef(null);

  useEffect(() => {
    let active = true;
    const loader = isOwnProfile ? getMe() : getPublicUser(userId);
    loader
      .then((data) => {
        if (!active) return;
        setProfile(data);
        setDisplayName(data.display_name ?? "");
        setAreaId(data.area_id ? String(data.area_id) : "");
        setBio(data.bio ?? "");
        setError("");
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message || "Could not load profile.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [isOwnProfile, userId]);

  async function handleSaveProfile(e) {
    e.preventDefault();
    setSavingProfile(true);
    setStatusMessage(null);
    try {
      const updated = await updateMe({
        display_name: displayName.trim(),
        area_id: areaId ? Number(areaId) : null,
        bio: bio.trim() || null,
      });
      setProfile(updated);
      onUserUpdated?.(updated);
      setStatusMessage({ type: "success", text: "Profile updated." });
    } catch (err) {
      setStatusMessage({ type: "error", text: err.message || "Failed to update profile." });
    } finally {
      setSavingProfile(false);
    }
  }

  async function handleChangePassword(e) {
    e.preventDefault();
    setSavingPassword(true);
    setStatusMessage(null);
    try {
      await changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setStatusMessage({ type: "success", text: "Password changed." });
    } catch (err) {
      setStatusMessage({ type: "error", text: err.message || "Failed to change password." });
    } finally {
      setSavingPassword(false);
    }
  }

  async function handlePhotoSelected(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingPhoto(true);
    setStatusMessage(null);
    try {
      const updated = await uploadMyPhoto(file);
      setProfile(updated);
      onUserUpdated?.(updated);
      setStatusMessage({ type: "success", text: "Profile photo updated." });
    } catch (err) {
      setStatusMessage({ type: "error", text: err.message || "Failed to upload photo." });
    } finally {
      setUploadingPhoto(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  if (loading) {
    return <p className="yg-profile-sub">Loading profile…</p>;
  }

  if (error || !profile) {
    return (
      <EmptyState
        title="Profile unavailable"
        description={error || "We could not find this profile."}
        action={onBack ? <Button onClick={onBack}>Back</Button> : null}
      />
    );
  }

  const areaLabel =
    areas.find((a) => Number(a.id) === Number(profile.area_id))?.name ||
    profile.area ||
    "Addis Ababa";

  const initial = (profile.display_name || "U").slice(0, 1).toUpperCase();

  return (
    <div className="yg-profile-page">
      {onBack ? (
        <div>
          <Button variant="secondary" size="small" onClick={onBack}>
            ← Back
          </Button>
        </div>
      ) : null}

      {statusMessage ? (
        <div
          role="status"
          className={`yg-profile-banner ${statusMessage.type === "error" ? "is-error" : "is-success"}`}
        >
          <span>{statusMessage.text}</span>
          <Button size="small" variant="secondary" onClick={() => setStatusMessage(null)}>
            Dismiss
          </Button>
        </div>
      ) : null}

      <section className="yg-profile-header-card">
        <div className="yg-profile-identity">
          {profile.photo_url ? (
            <img className="yg-profile-avatar" src={profile.photo_url} alt={profile.display_name} />
          ) : (
            <div className="yg-profile-avatar yg-profile-avatar--fallback" aria-hidden="true">
              {initial}
            </div>
          )}
          <div className="yg-profile-meta">
            <h1>{profile.display_name}</h1>
            <p className="yg-profile-sub">
              {areaLabel}
              {profile.created_at ? ` · Member since ${formatDate(profile.created_at)}` : ""}
            </p>
            {profile.bio ? <p className="yg-profile-sub">{profile.bio}</p> : null}
            {isOwnProfile && profile.role === "admin" ? (
              <div style={{ marginTop: 8 }}>
                <Badge variant="sale">Admin</Badge>
              </div>
            ) : null}
          </div>
        </div>

        <div className="yg-profile-photo-actions">
          {isOwnProfile ? (
            <>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="yg-profile-file-input"
                onChange={handlePhotoSelected}
                aria-label="Upload profile photo"
              />
              <Button
                variant="secondary"
                size="small"
                disabled={uploadingPhoto}
                onClick={() => fileInputRef.current?.click()}
              >
                {uploadingPhoto ? "Uploading…" : "Change photo"}
              </Button>
              {onNavigate ? (
                <Button variant="secondary" size="small" onClick={() => onNavigate("my-listings")}>
                  My listings
                </Button>
              ) : null}
              {profile.role === "admin" && onNavigate ? (
                <Button size="small" onClick={() => onNavigate("admin")}>
                  Admin console
                </Button>
              ) : null}
            </>
          ) : (
            renderReportButton?.({
              targetType: "user",
              targetId: profile.id,
              label: "Report user",
            })
          )}
        </div>
      </section>

      {isOwnProfile && profile.status === "suspended" ? (
        <div role="alert" className="yg-profile-banner is-error">
          <strong>Account suspended:</strong>{" "}
          {profile.suspension_reason || "Your account is currently suspended."}
        </div>
      ) : null}

      <section className="yg-profile-stats" aria-label="Community activity">
        <div className="yg-profile-stat">
          <strong>{profile.activity?.listings_count ?? 0}</strong>
          <span>Listings</span>
        </div>
        <div className="yg-profile-stat">
          <strong>{profile.activity?.exchanges_count ?? 0}</strong>
          <span>Exchanges</span>
        </div>
        <div className="yg-profile-stat">
          <strong>{profile.activity?.giveaways_count ?? 0}</strong>
          <span>Giveaways</span>
        </div>
      </section>

      {isOwnProfile ? (
        <div className="yg-profile-grid">
          <form className="yg-profile-card" onSubmit={handleSaveProfile}>
            <h2>Edit profile</h2>
            <FormField
              label="Display name"
              id="profile-display-name"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              minLength={2}
              maxLength={60}
              required
            />
            <FormField
              label="Neighborhood / area"
              id="profile-area"
              type="select"
              value={areaId}
              onChange={(e) => setAreaId(e.target.value)}
              options={[
                { value: "", label: "Select area" },
                ...areas.map((area) => ({ value: String(area.id), label: area.name })),
              ]}
            />
            <FormField
              label="Bio"
              id="profile-bio"
              type="textarea"
              value={bio}
              onChange={(e) => setBio(e.target.value)}
              maxLength={280}
              rows={3}
              placeholder="Tell neighbors a little about what you sell or swap."
            />
            <div>
              <Button type="submit" disabled={savingProfile}>
                {savingProfile ? "Saving…" : "Save changes"}
              </Button>
            </div>
          </form>

          <form className="yg-profile-card" onSubmit={handleChangePassword}>
            <h2>Change password</h2>
            <FormField
              label="Current password"
              id="profile-cur-pw"
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              required
            />
            <FormField
              label="New password"
              id="profile-new-pw"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              helperText="At least 8 characters with a letter and a number."
              minLength={8}
              maxLength={72}
              required
            />
            <div>
              <Button type="submit" variant="secondary" disabled={savingPassword}>
                {savingPassword ? "Updating…" : "Update password"}
              </Button>
            </div>
          </form>
        </div>
      ) : null}
    </div>
  );
}
