import { fireEvent, render, screen } from "@testing-library/react-native";
import { useState } from "react";

import { Choice } from "./Choice";
import { Stepper } from "./Stepper";

function Counter({ max = 3 }: { max?: number }) {
  const [n, setN] = useState(2);
  return <Stepper label="Bedrooms" value={n} min={0} max={max} onChange={setN} />;
}

describe("Stepper", () => {
  it("counts within its bounds", async () => {
    await render(<Counter />);
    const more = screen.getByRole("button", { name: "More: Bedrooms" });
    await fireEvent.press(more);
    expect(screen.getByLabelText("Bedrooms: 3")).toBeTruthy();
    await fireEvent.press(more);
    expect(screen.getByLabelText("Bedrooms: 3")).toBeTruthy();
    expect(more).toBeDisabled();
    for (let i = 0; i < 5; i++) await fireEvent.press(screen.getByRole("button", { name: "Fewer: Bedrooms" }));
    expect(screen.getByLabelText("Bedrooms: 0")).toBeTruthy();
  });
});

describe("Choice", () => {
  it("is a radio group that reports the chosen value", async () => {
    const onChange = jest.fn();
    await render(
      <Choice
        label="Dining"
        options={[
          { value: "separate", label: "Separate room" },
          { value: "none", label: "No dining" },
        ]}
        value="separate"
        onChange={onChange}
      />,
    );
    expect(screen.getByRole("radio", { name: "Separate room" })).toBeChecked();
    await fireEvent.press(screen.getByRole("radio", { name: "No dining" }));
    expect(onChange).toHaveBeenCalledWith("none");
  });
});
