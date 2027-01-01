import { fireEvent, render, screen, waitFor } from "@testing-library/react";
jest.mock("./SaveHeartButton.css", () => ({}));
import SaveHeartButton from "./SaveHeartButton";

describe("SaveHeartButton", () => {
  test("switches between unsaved and saved states", async () => {
    const onToggle = jest.fn();
    render(<SaveHeartButton onToggle={onToggle} />);

    const button = screen.getByRole("button", { name: "Save" });
    expect(button).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(button);

    await waitFor(() =>
      expect(onToggle).toHaveBeenCalledWith(true),
    );
    expect(screen.getByRole("button", { name: "Saved" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  test("supports controlled saved state", () => {
    render(<SaveHeartButton saved />);
    expect(screen.getByRole("button", { name: "Saved" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  test("can be disabled and loading", () => {
    const { rerender } = render(<SaveHeartButton disabled />);
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
    rerender(<SaveHeartButton loading />);
    expect(screen.getByRole("button")).toBeDisabled();
  });
});
