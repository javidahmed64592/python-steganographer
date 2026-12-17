import { render, screen } from "@testing-library/react";

import Footer from "@/components/Footer";
import { site } from "@/lib/site";

describe("Footer", () => {
  it("shows the site's prompt and command", () => {
    render(<Footer />);

    const footer = screen.getByRole("contentinfo");
    expect(footer).toHaveTextContent(site.prompt);
    expect(footer).toHaveTextContent(site.command);
  });

  it("stays at the bottom of the page", () => {
    render(<Footer />);

    expect(screen.getByRole("contentinfo")).toHaveClass("fixed", "bottom-0");
  });
});
