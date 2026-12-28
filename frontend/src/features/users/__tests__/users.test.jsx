import { fireEvent, render, screen, waitFor } from "@testing-library/react";

jest.mock("../../../ui/tokens.css", () => ({}));
jest.mock("../../../ui/ui.css", () => ({}));
jest.mock("../../../ui/Badge/Badge.css", () => ({}));
jest.mock("../../../ui/Button/Button.css", () => ({}));
jest.mock("../../../ui/Card/Card.css", () => ({}));
jest.mock("../../../ui/EmptyState/EmptyState.css", () => ({}));
jest.mock("../../../ui/FormField/FormField.css", () => ({}));
jest.mock("../../../ui/Layout/Layout.css", () => ({}));
jest.mock("../../../ui/Modal/Modal.css", () => ({}));
jest.mock("../users.css", () => ({}));

jest.mock("../api", () => ({
  getMe: jest.fn(),
  getPublicUser: jest.fn(),
  updateMe: jest.fn(),
  changePassword: jest.fn(),
  uploadMyPhoto: jest.fn(),
}));

import * as api from "../api";
import { ProfilePage } from "../ProfilePage";

describe("ProfilePage (N6)", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test("loads and updates own profile", async () => {
    api.getMe.mockResolvedValue({
      id: 1,
      display_name: "Abebe K.",
      email: "abebe@yenegebeya.local",
      area_id: 2,
      area: "Bole",
      bio: "Hello",
      role: "member",
      status: "active",
      activity: { listings_count: 3, exchanges_count: 1, giveaways_count: 2 },
    });
    api.updateMe.mockResolvedValue({
      id: 1,
      display_name: "Abebe Updated",
      email: "abebe@yenegebeya.local",
      area_id: 2,
      area: "Bole",
      bio: "Hello",
      role: "member",
      status: "active",
      activity: { listings_count: 3, exchanges_count: 1, giveaways_count: 2 },
    });

    const onUserUpdated = jest.fn();
    render(
      <ProfilePage
        currentUser={{ id: 1, role: "member" }}
        areas={[{ id: 2, name: "Bole" }]}
        onUserUpdated={onUserUpdated}
      />,
    );

    expect(await screen.findByText("Abebe K.")).toBeInTheDocument();

    const nameInput = screen.getByLabelText(/Display name/i);
    fireEvent.change(nameInput, { target: { value: "Abebe Updated" } });
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));

    await waitFor(() => {
      expect(api.updateMe).toHaveBeenCalledWith({
        display_name: "Abebe Updated",
        area_id: 2,
        bio: "Hello",
      });
    });
    expect(onUserUpdated).toHaveBeenCalled();
  });
});
