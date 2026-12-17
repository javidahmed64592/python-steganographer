import { render, screen } from "@testing-library/react";

import NotFound from "@/app/not-found";
import { site } from "@/lib/site";

describe("NotFound", () => {
  it("shows the site's name and the error", () => {
    render(<NotFound />);

    expect(screen.getByText(site.name)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "404" })).toBeInTheDocument();
  });
});
