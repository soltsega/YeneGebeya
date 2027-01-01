import { useCallback, useEffect, useState } from "react";

import { Button, FormField, Layout, Modal } from "../ui";
import {
  BrowsePage,
  ListingDetailPage,
  configureMarketplaceApi,
} from "../features/marketplace";
import {
  ListingForm,
  MyListingsPage,
  closeListing,
  configureListingsApi,
} from "../features/listings";
import {
  ExchangePanel,
  MyExchangesPage,
  configureExchangesApi,
} from "../features/exchanges";
import { CommentsSection, CommunityFeed, configureSocialApi } from "../features/social";
import { ProfilePage, configureUsersApi } from "../features/users";
import { AdminDashboard, ReportButton, configureAdminApi } from "../features/admin";
import GiveawayPanel from "../features/giveaways/GiveawayPanel";
import {
  ConversationList,
  ConversationView,
  MessageSellerButton,
  NotificationList,
  UnreadBadge,
  configureMessagingApi,
} from "../features/messaging";
import { LegalPage } from "./LegalPage";

import "./app.css";

const TOKEN_STORAGE_KEY = "yg_access_token";

function readStoredToken() {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

function writeStoredToken(token) {
  try {
    if (token) window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    else window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage errors in restricted environments.
  }
}

let currentToken = readStoredToken();
let unauthorizedHandler = null;

configureMessagingApi({
  baseUrl: "/api/v1",
  getToken: () => currentToken,
  onUnauthorized: () => unauthorizedHandler?.(),
});
configureMarketplaceApi({
  baseUrl: "/api/v1",
  getToken: () => currentToken,
});
configureSocialApi({
  baseUrl: "/api/v1",
  getToken: () => currentToken,
  onUnauthorized: () => unauthorizedHandler?.(),
});
configureListingsApi({
  baseUrl: "/api/v1",
  getToken: () => currentToken,
  onUnauthorized: () => unauthorizedHandler?.(),
});
configureExchangesApi({
  baseUrl: "/api/v1",
  getToken: () => currentToken,
  onUnauthorized: () => unauthorizedHandler?.(),
});
configureUsersApi({
  baseUrl: "/api/v1",
  getToken: () => currentToken,
});
configureAdminApi({
  baseUrl: "/api/v1",
  getToken: () => currentToken,
});

async function apiJson(method, path, body) {
  const headers = { Accept: "application/json" };
  if (currentToken) headers.Authorization = `Bearer ${currentToken}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const response = await fetch(`/api/v1${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(data?.error?.message || `Request failed (${response.status})`);
  }
  return data;
}

function AuthModal({ open, onClose, onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [agreedToTerms, setAgreedToTerms] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    if (mode === "register" && !agreedToTerms) {
      setError("Please agree to the Terms of Service and Privacy Policy to create an account.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const endpoint = mode === "login" ? "/auth/login" : "/auth/register";
      const payload =
        mode === "login"
          ? { email, password }
          : { full_name: fullName, email, password };
      const auth = await apiJson("POST", endpoint, payload);
      onAuthenticated(auth);
      setPassword("");
      setAgreedToTerms(false);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={open}
      title={mode === "login" ? "Sign in to YeneGebeya" : "Create an account"}
      onClose={onClose}
    >
      <div className="app-form">
        <div className="app-nav" style={{ padding: 0 }}>
          <Button
            size="small"
            variant={mode === "login" ? "primary" : "secondary"}
            onClick={() => {
              setMode("login");
              setError("");
            }}
          >
            Sign in
          </Button>
          <Button
            size="small"
            variant={mode === "register" ? "primary" : "secondary"}
            onClick={() => {
              setMode("register");
              setError("");
            }}
          >
            Register
          </Button>
        </div>

        <form className="app-form" onSubmit={handleSubmit}>
          {mode === "register" && (
            <FormField
              label="Full name"
              name="auth-full-name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
          )}
          <FormField
            label="Email"
            name="auth-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <FormField
            label="Password"
            name="auth-password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            helperText={
              mode === "register"
                ? "At least 8 characters with a letter and a number"
                : undefined
            }
            required
          />
          {mode === "register" && (
            <label className="app-checkbox-row">
              <input
                type="checkbox"
                checked={agreedToTerms}
                onChange={(e) => setAgreedToTerms(e.target.checked)}
                required
              />
              <span>
                I agree to the{" "}
                <a
                  href="/terms"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="app-inline-link"
                >
                  Terms of Service
                </a>{" "}
                and{" "}
                <a
                  href="/privacy"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="app-inline-link"
                >
                  Privacy Policy
                </a>
                .
              </span>
            </label>
          )}
          {error && (
            <p role="alert" className="app-error">
              {error}
            </p>
          )}
          <div className="app-header-actions">
            <Button type="submit" loading={busy}>
              {mode === "login" ? "Sign in" : "Create account"}
            </Button>
            <Button type="button" variant="secondary" onClick={onClose}>
              Cancel
            </Button>
          </div>
        </form>
      </div>
    </Modal>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(currentToken);
  const [areas, setAreas] = useState([]);
  const [categories, setCategories] = useState([]);
  const [view, setView] = useState(() => {
    const path = window.location.pathname.replace(/\/+$/, "");
    if (path === "/privacy") return "privacy";
    if (path === "/terms") return "terms";
    return "browse";
  });
  const [selectedListingId, setSelectedListingId] = useState(null);
  const [activeConversation, setActiveConversation] = useState(null);
  const [browseVersion, setBrowseVersion] = useState(0);
  const [authOpen, setAuthOpen] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [editingListing, setEditingListing] = useState(null);
  const [notice, setNotice] = useState("");

  const handleSignOut = useCallback(() => {
    apiJson("POST", "/auth/logout").catch(() => {});
    currentToken = null;
    writeStoredToken(null);
    setToken(null);
    setUser(null);
    setActiveConversation(null);
    if (
      view === "chat" ||
      view === "messages" ||
      view === "notifications" ||
      view === "exchanges" ||
      view === "my-listings" ||
      view === "profile" ||
      view === "admin"
    ) {
      setView("browse");
    }
  }, [view]);

  useEffect(() => {
    unauthorizedHandler = () => {
      currentToken = null;
      writeStoredToken(null);
      setToken(null);
      setUser(null);
      setAuthOpen(true);
    };
  }, []);

  useEffect(() => {
    Promise.all([apiJson("GET", "/areas"), apiJson("GET", "/categories")])
      .then(([areaRows, catRows]) => {
        setAreas(areaRows);
        setCategories(catRows);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!token) return;
    apiJson("GET", "/me")
      .then((me) => setUser(me))
      .catch(() => {
        currentToken = null;
        writeStoredToken(null);
        setToken(null);
        setUser(null);
      });
  }, [token]);

  const openListing = (id) => {
    setSelectedListingId(id);
    setView("detail");
    setNotice("");
  };

  const openConv = (conversation) => {
    setActiveConversation(conversation);
    setView("chat");
    setNotice("");
  };

  const requireLogin = () => {
    setAuthOpen(true);
  };

  const handleCloseListing = async (listing, reason, reloadDetail) => {
    try {
      await closeListing(listing.id, reason);
      setNotice(`Listing marked as ${reason}.`);
      setBrowseVersion((v) => v + 1);
      reloadDetail?.();
    } catch (err) {
      setNotice(err.message);
    }
  };

  const handleNavigate = (link) => {
    const msgMatch = /^\/messages\/(\d+)$/.exec(link);
    if (msgMatch) {
      setActiveConversation({ id: Number(msgMatch[1]) });
      setView("chat");
      return;
    }
    const listingMatch = /^\/listings\/(\d+)$/.exec(link);
    if (listingMatch) {
      openListing(Number(listingMatch[1]));
      return;
    }
    if (link.startsWith("/exchanges/")) {
      setView("exchanges");
      return;
    }
    if (link.startsWith("/posts/")) {
      setView("community");
      return;
    }
    setNotice(`Opened route: ${link}`);
  };

  const isAuthenticated = Boolean(user && token);
  const userKey = user?.id ?? "guest";

  return (
    <>
      <Layout
        header={
          <div className="app-header">
            <h1
              className="app-brand"
              onClick={() => {
                setView("browse");
                setBrowseVersion((v) => v + 1);
              }}
            >
              <img src="/favicon.png" alt="" className="app-brand-icon" />
              <span>
                Yene<span className="app-brand-accent">Gebeya</span>
              </span>
            </h1>
            <div className="app-header-actions">
              {isAuthenticated ? (
                <>
                  <span style={{ fontSize: "0.9rem" }}>
                    Signed in as <strong>{user.display_name}</strong>
                  </span>
                  <Button
                    size="small"
                    onClick={() => {
                      setEditingListing(null);
                      setFormOpen(true);
                    }}
                  >
                    + Post item
                  </Button>
                  <Button size="small" variant="secondary" onClick={handleSignOut}>
                    Sign out
                  </Button>
                </>
              ) : (
                <Button size="small" onClick={() => setAuthOpen(true)}>
                  Sign in / Register
                </Button>
              )}
            </div>
          </div>
        }
        navigation={
          <div className="app-nav">
            <button
              type="button"
              className={`app-tab ${view === "browse" || view === "detail" ? "app-tab--active" : ""}`}
              onClick={() => {
                setView("browse");
                setBrowseVersion((v) => v + 1);
              }}
            >
              Browse
            </button>
            <button
              type="button"
              className={`app-tab ${view === "community" ? "app-tab--active" : ""}`}
              onClick={() => setView("community")}
            >
              Community
            </button>
            <button
              type="button"
              className={`app-tab ${view === "exchanges" ? "app-tab--active" : ""}`}
              onClick={() => {
                if (!isAuthenticated) {
                  requireLogin();
                  return;
                }
                setView("exchanges");
              }}
            >
              Exchanges
            </button>
            <button
              type="button"
              className={`app-tab ${view === "my-listings" ? "app-tab--active" : ""}`}
              onClick={() => {
                if (!isAuthenticated) {
                  requireLogin();
                  return;
                }
                setView("my-listings");
              }}
            >
              My Listings
            </button>
            <button
              type="button"
              className={`app-tab ${view === "messages" || view === "chat" ? "app-tab--active" : ""}`}
              onClick={() => {
                if (!isAuthenticated) {
                  requireLogin();
                  return;
                }
                setView("messages");
              }}
            >
              Messages
            </button>
            {isAuthenticated && (
              <button
                type="button"
                className={`app-tab ${view === "profile" ? "app-tab--active" : ""}`}
                onClick={() => setView("profile")}
              >
                Profile
              </button>
            )}
            {user?.role === "admin" && (
              <button
                type="button"
                className={`app-tab ${view === "admin" ? "app-tab--active" : ""}`}
                onClick={() => setView("admin")}
              >
                Admin
              </button>
            )}
            {isAuthenticated && (
              <div style={{ marginLeft: "auto" }}>
                <UnreadBadge
                  key={`badge-${userKey}`}
                  label="Alerts"
                  onClick={() => setView("notifications")}
                />
              </div>
            )}
          </div>
        }
        bottomNavigation={
          <div className="app-bottom-nav">
            <button
              type="button"
              className={`app-bottom-tab ${view === "browse" || view === "detail" ? "app-bottom-tab--active" : ""}`}
              onClick={() => {
                setView("browse");
                setBrowseVersion((v) => v + 1);
              }}
            >
              Home
            </button>
            <button
              type="button"
              className={`app-bottom-tab ${view === "exchanges" ? "app-bottom-tab--active" : ""}`}
              onClick={() => {
                if (!isAuthenticated) {
                  requireLogin();
                  return;
                }
                setView("exchanges");
              }}
            >
              Swaps
            </button>
            <button
              type="button"
              className="app-bottom-post"
              onClick={() => {
                if (!isAuthenticated) {
                  requireLogin();
                  return;
                }
                setEditingListing(null);
                setFormOpen(true);
              }}
            >
              + Post
            </button>
            <button
              type="button"
              className={`app-bottom-tab ${view === "messages" || view === "chat" ? "app-bottom-tab--active" : ""}`}
              onClick={() => {
                if (!isAuthenticated) {
                  requireLogin();
                  return;
                }
                setView("messages");
              }}
            >
              Chats
            </button>
            <button
              type="button"
              className={`app-bottom-tab ${view === "community" ? "app-bottom-tab--active" : ""}`}
              onClick={() => setView("community")}
            >
              Community
            </button>
          </div>
        }
      >
        <div className="app-stack">
          {notice && (
            <div className="app-notice" role="status">
              <span>{notice}</span>
              <Button size="small" variant="secondary" onClick={() => setNotice("")}>
                Dismiss
              </Button>
            </div>
          )}

          {view === "browse" && (
            <BrowsePage
              key={`browse-${browseVersion}`}
              categories={categories}
              areas={areas}
              onSelectListing={openListing}
            />
          )}

          {view === "detail" && selectedListingId && (
            <ListingDetailPage
              key={`detail-${selectedListingId}-${userKey}-${browseVersion}`}
              listingId={selectedListingId}
              isAuthenticated={isAuthenticated}
              onBack={() => setView("browse")}
              onRequireLogin={requireLogin}
              renderMessageButton={(listing) => (
                <MessageSellerButton
                  listingId={listing.id}
                  canMessage={listing.viewer_actions.can_message}
                  isAuthenticated={isAuthenticated}
                  onOpen={openConv}
                  onRequireLogin={requireLogin}
                />
              )}
              renderOwnerActions={(listing, reload) =>
                listing.owner.id === user?.id && listing.status === "available" ? (
                  <>
                    <Button
                      size="small"
                      variant="secondary"
                      onClick={() => {
                        setEditingListing(listing);
                        setFormOpen(true);
                      }}
                    >
                      Edit
                    </Button>
                    {listing.type === "sale" && (
                      <Button
                        size="small"
                        onClick={() => handleCloseListing(listing, "sold", reload)}
                      >
                        Mark sold
                      </Button>
                    )}
                    <Button
                      size="small"
                      variant="secondary"
                      onClick={() => handleCloseListing(listing, "withdrawn", reload)}
                    >
                      Withdraw listing
                    </Button>
                  </>
                ) : null
              }
              renderGiveawayPanel={(listing, reload) => (
                <GiveawayPanel
                  key={`ga-${listing.id}-${userKey}-${listing.status}`}
                  listing={listing}
                  accessToken={token}
                  authenticated={isAuthenticated}
                  isOwner={listing.owner.id === user?.id}
                  isSelectedRecipient={Boolean(listing.my_interest?.selected)}
                  viewerActions={{
                    isOwner: listing.owner.id === user?.id,
                    isSelectedRecipient: Boolean(listing.my_interest?.selected),
                    interest: listing.my_interest,
                  }}
                  onLogin={requireLogin}
                  onStateChange={reload}
                />
              )}
              renderExchangePanel={(listing) => (
                <ExchangePanel
                  key={`ex-${listing.id}-${userKey}-${listing.status}`}
                  listing={listing}
                  currentUserId={user?.id ?? null}
                  isAuthenticated={isAuthenticated}
                  onRequireLogin={requireLogin}
                  onProposalCreated={() => setNotice("Exchange proposal sent.")}
                />
              )}
              renderComments={(listing) => (
                <CommentsSection
                  key={`comments-${listing.id}-${userKey}`}
                  listingId={listing.id}
                  listingOwnerId={listing.owner.id}
                  currentUserId={user?.id ?? null}
                  isAuthenticated={isAuthenticated}
                  onRequireLogin={requireLogin}
                />
              )}
              renderReportButton={(listing) =>
                listing.owner.id !== user?.id ? (
                  <ReportButton
                    targetType="listing"
                    targetId={listing.id}
                    isAuthenticated={isAuthenticated}
                    onRequireAuth={requireLogin}
                    label="Report listing"
                  />
                ) : null
              }
            />
          )}

          {view === "community" && (
            <CommunityFeed
              key={`feed-${userKey}`}
              currentUserId={user?.id ?? null}
              isAuthenticated={isAuthenticated}
              onRequireLogin={requireLogin}
            />
          )}

          {view === "exchanges" && (
            <MyExchangesPage
              key={`exchanges-${userKey}-${browseVersion}`}
              onOpenListing={openListing}
            />
          )}

          {view === "my-listings" && (
            <MyListingsPage
              key={`my-listings-${userKey}-${browseVersion}`}
              onOpenListing={openListing}
              onCreateNew={() => {
                setEditingListing(null);
                setFormOpen(true);
              }}
              onChanged={() => setBrowseVersion((v) => v + 1)}
            />
          )}

          {view === "messages" && (
            <div className="app-messaging-shell">
              <ConversationList
                key={`list-${userKey}`}
                currentUserId={user?.id}
                onOpenConversation={openConv}
                onOpenNotifications={() => setView("notifications")}
              />
            </div>
          )}

          {view === "chat" && activeConversation && (
            <div className="app-messaging-shell">
              <ConversationView
                key={`chat-${userKey}-${activeConversation.id}`}
                conversationId={activeConversation.id}
                conversation={activeConversation.other_user ? activeConversation : undefined}
                currentUserId={user?.id}
                onBack={() => setView("messages")}
              />
            </div>
          )}

          {view === "notifications" && (
            <div className="app-messaging-shell">
              <NotificationList
                key={`notif-${userKey}`}
                onNavigate={handleNavigate}
                onBack={() => setView("messages")}
              />
            </div>
          )}

          {view === "profile" && isAuthenticated && (
            <ProfilePage
              key={`profile-${userKey}`}
              currentUser={user}
              areas={areas}
              onUserUpdated={(updated) => setUser(updated)}
              onNavigate={(target) => setView(target)}
              onBack={() => setView("browse")}
              renderReportButton={({ targetType, targetId, label }) => (
                <ReportButton
                  targetType={targetType}
                  targetId={targetId}
                  isAuthenticated={isAuthenticated}
                  onRequireAuth={requireLogin}
                  label={label}
                />
              )}
            />
          )}

          {view === "admin" && user?.role === "admin" && (
            <AdminDashboard
              key={`admin-${userKey}`}
              onCategoriesChanged={() => {
                apiJson("GET", "/categories")
                  .then((catRows) => setCategories(catRows))
                  .catch(() => {});
              }}
            />
          )}

          {(view === "privacy" || view === "terms") && (
            <LegalPage
              doc={view}
              onBack={() => setView("browse")}
            />
          )}

          <footer className="app-footer">
            <div className="app-footer-grid">
              <div className="app-footer-col">
                <span className="app-brand" style={{ fontSize: "1.1rem", cursor: "default" }}>
                  <img
                    src="/favicon.png"
                    alt=""
                    className="app-brand-icon"
                    style={{ width: 26, height: 26, borderRadius: 6 }}
                  />
                  <span>
                    Yene<span className="app-brand-accent">Gebeya</span>
                  </span>
                </span>
                <p className="app-footer-tagline">
                  Buy, give away, and exchange items safely with people in your community.
                </p>
                <p className="app-footer-safety">
                  Meet in a public place and inspect items before handing over cash or swapping.
                </p>
              </div>

              <div className="app-footer-col">
                <h3 className="app-footer-heading">Explore</h3>
                <nav className="app-footer-links" aria-label="Explore links">
                  <button
                    type="button"
                    className="app-footer-link"
                    onClick={() => {
                      setView("browse");
                      setBrowseVersion((v) => v + 1);
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                  >
                    Browse marketplace
                  </button>
                  <button
                    type="button"
                    className="app-footer-link"
                    onClick={() => {
                      setView("community");
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                  >
                    Community feed
                  </button>
                  <button
                    type="button"
                    className="app-footer-link"
                    onClick={() => {
                      if (!isAuthenticated) {
                        requireLogin();
                        return;
                      }
                      setEditingListing(null);
                      setFormOpen(true);
                    }}
                  >
                    Post an item
                  </button>
                </nav>
              </div>

              <div className="app-footer-col">
                <h3 className="app-footer-heading">Account</h3>
                <nav className="app-footer-links" aria-label="Account links">
                  <button
                    type="button"
                    className="app-footer-link"
                    onClick={() => {
                      if (!isAuthenticated) {
                        requireLogin();
                        return;
                      }
                      setView("my-listings");
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                  >
                    My listings
                  </button>
                  <button
                    type="button"
                    className="app-footer-link"
                    onClick={() => {
                      if (!isAuthenticated) {
                        requireLogin();
                        return;
                      }
                      setView("exchanges");
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                  >
                    Exchanges
                  </button>
                  <button
                    type="button"
                    className="app-footer-link"
                    onClick={() => {
                      if (!isAuthenticated) {
                        requireLogin();
                        return;
                      }
                      setView("messages");
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                  >
                    Messages &amp; alerts
                  </button>
                </nav>
              </div>
            </div>

            <div className="app-footer-bottom">
              <p className="app-footer-copy">
                © {new Date().getFullYear()} YeneGebeya Community Marketplace
              </p>
              <div className="app-footer-legal">
                <a
                  href="/privacy"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="app-footer-hyperlink"
                >
                  Privacy Policy
                </a>
                <span className="app-footer-copy" aria-hidden="true">
                  ·
                </span>
                <a
                  href="/terms"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="app-footer-hyperlink"
                >
                  Terms of Service
                </a>
              </div>
              <p className="app-footer-copy">
                Built for local buying, giving away, and swapping
              </p>
            </div>
          </footer>
        </div>
      </Layout>

      <AuthModal
        open={authOpen}
        onClose={() => setAuthOpen(false)}
        onAuthenticated={(auth) => {
          currentToken = auth.token;
          writeStoredToken(auth.token);
          setToken(auth.token);
          setUser(auth.user);
          setNotice(`Welcome, ${auth.user.display_name}!`);
          setBrowseVersion((v) => v + 1);
        }}
      />

      {formOpen && (
        <ListingForm
          key={editingListing ? `edit-${editingListing.id}` : "new-listing"}
          open={formOpen}
          initialListing={editingListing}
          areas={areas}
          categories={categories}
          onClose={() => {
            setFormOpen(false);
            setEditingListing(null);
          }}
          onSaved={(saved) => {
            setNotice(
              editingListing
                ? `Updated "${saved.title}".`
                : `Published "${saved.title}".`,
            );
            setBrowseVersion((v) => v + 1);
            openListing(saved.id);
          }}
        />
      )}
    </>
  );
}
