import { render, screen } from "@testing-library/react";
jest.mock("./RatingStars.css", () => ({}));
import RatingStars from "./RatingStars";

describe("RatingStars", () => {
  test("exposes an accurate accessible rating", () => {
    render(<RatingStars value={4.9} />);
    expect(screen.getByRole("img", { name: "4.9 rating" })).toBeVisible();
    expect(screen.getByText("4.9")).toBeVisible();
  });

  test("supports the text-only screenshot treatment", () => {
    render(<RatingStars value={4.5} showStars={false} />);
    expect(screen.getByText("4.5")).toBeVisible();
  });

  test("clamps invalid ratings", () => {
    render(<RatingStars value={99} />);
    expect(screen.getByRole("img", { name: "5.0 rating" })).toBeVisible();
  });
});
