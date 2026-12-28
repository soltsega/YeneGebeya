import { fireEvent, render, screen } from "@testing-library/react";

jest.mock("../../ui/tokens.css", () => ({}));
jest.mock("../../ui/ui.css", () => ({}));
jest.mock("../../ui/Badge/Badge.css", () => ({}));
jest.mock("../../ui/Button/Button.css", () => ({}));
jest.mock("../../ui/Card/Card.css", () => ({}));
jest.mock("../../ui/EmptyState/EmptyState.css", () => ({}));
jest.mock("../../ui/FormField/FormField.css", () => ({}));
jest.mock("../../ui/Layout/Layout.css", () => ({}));
jest.mock("../../ui/Modal/Modal.css", () => ({}));
jest.mock("../../features/marketplace/marketplace.css", () => ({}));
jest.mock("../../features/listings/listings.css", () => ({}));
jest.mock("../../features/exchanges/exchanges.css", () => ({}));
jest.mock("../../features/social/social.css", () => ({}));
jest.mock("../../features/giveaways/GiveawayPanel.css", () => ({}));
jest.mock("../../features/giveaways/GiveawayInterestList.css", () => ({}));
jest.mock("../../features/users/users.css", () => ({}));
jest.mock("../../features/admin/admin.css", () => ({}));
jest.mock("../app.css", () => ({}));

import App from "../App";

describe("Privacy Policy & Terms of Service", () => {
  beforeEach(() => {
    globalThis.fetch = jest.fn((url) => {
      if (String(url).includes("/areas") || String(url).includes("/categories")) {
        return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve([]) });
      }
      return Promise.resolve({
        ok: true,
        status: 200,
        json: () => Promise.resolve({ items: [], total: 0, page: 1, page_size: 20 }),
      });
    });
  });

  afterEach(() => {
    jest.restoreAllMocks();
  });

  test("footer has Privacy Policy and Terms of Service hyperlinks opening in a new page", () => {
    render(<App />);

    const privacyLink = screen.getByRole("link", { name: "Privacy Policy" });
    const termsLink = screen.getByRole("link", { name: "Terms of Service" });
    expect(privacyLink).toHaveAttribute("href", "/privacy");
    expect(privacyLink).toHaveAttribute("target", "_blank");
    expect(termsLink).toHaveAttribute("href", "/terms");
    expect(termsLink).toHaveAttribute("target", "_blank");
  });

  test("sign up form shows Terms of Service and Privacy Policy agreement checkbox with links", () => {
    render(<App />);

    fireEvent.click(screen.getByRole("button", { name: /Sign in \/ Register/i }));
    fireEvent.click(screen.getByRole("button", { name: "Register" }));

    const checkbox = screen.getByRole("checkbox");
    expect(checkbox).not.toBeChecked();
    expect(checkbox).toBeRequired();
    expect(screen.getByText(/I agree to the/i)).toBeInTheDocument();

    const modalTerms = screen.getAllByRole("link", { name: "Terms of Service" })[1];
    const modalPrivacy = screen.getAllByRole("link", { name: "Privacy Policy" })[1];
    expect(modalTerms).toHaveAttribute("href", "/terms");
    expect(modalTerms).toHaveAttribute("target", "_blank");
    expect(modalPrivacy).toHaveAttribute("href", "/privacy");
    expect(modalPrivacy).toHaveAttribute("target", "_blank");
  });

  test("navigating to /privacy renders full Privacy Policy page with navbar and footer", () => {
    window.history.pushState({}, "", "/privacy");
    render(<App />);

    expect(screen.getByRole("heading", { name: "Privacy Policy" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /1\. Information We Collect/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Browse" })).toBeInTheDocument();
    expect(screen.getByText(/Built for local buying, giving away, and swapping/i)).toBeInTheDocument();
    window.history.pushState({}, "", "/");
  });
});
