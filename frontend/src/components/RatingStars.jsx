import { Star } from "lucide-react";
export default function RatingStars({ value, onChange }) {
  return (
    <div className="stars">
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          type="button"
          key={n}
          aria-label={`Rate ${n} out of 5`}
          aria-pressed={value === n}
          onClick={() => onChange(n)}
        >
          <Star
            fill={n <= value ? "#e9b95f" : "none"}
            color={n <= value ? "#e9b95f" : "#aaa"}
          />
        </button>
      ))}
    </div>
  );
}
