import { render, screen } from "@testing-library/react";
jest.mock("./VerifiedBadge.css", () => ({}));
jest.mock("../Badge/Badge.css", () => ({}));
import VerifiedBadge from "./VerifiedBadge";

describe("VerifiedBadge", () => {
  test("renders an accessible verified badge", () => {
    render(<VerifiedBadge />);
    expect(screen.getByRole("status", { name: "Verified" })).toBeVisible();
  });

  test("supports a custom label", () => {
    render(<VerifiedBadge label="Identity checked" />);
    expect(screen.getByRole("status", { name: "Identity checked" })).toBeVisible();
  });
});
