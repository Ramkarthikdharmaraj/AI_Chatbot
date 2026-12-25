import { z } from "zod";

const passwordPattern = /^(?=.*[a-z])(?=.*[A-Z])(?=.*[0-9])(?=.*[^A-Za-z0-9\s]).{12,128}$/;
const namePattern = /^[A-Za-z][A-Za-z0-9 _'-]{1,59}$/;

export const registerSchema = z.object({
  display_name: z.string().trim().regex(namePattern, "Use 2–60 letters, numbers, spaces, apostrophes, or hyphens"),
  email: z.email("Enter a valid email address").max(255).transform(value => value.toLowerCase()),
  password: z.string().regex(passwordPattern, "Use 12+ characters with upper, lower, number, and symbol"),
});

export const loginSchema = z.object({
  email: z.email("Enter a valid email address").transform(value => value.toLowerCase()),
  password: z.string().min(1, "Enter your password").max(128),
});

export const questionSchema = z.string().trim().min(2, "Enter a longer question")
  .max(2000, "Questions must be under 2000 characters")
  .refine(value => !/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/.test(value), "Question contains unsupported characters");

export const fileSchema = z.custom<File>(value => typeof File !== "undefined" && value instanceof File,
  "Select a file").refine(file => /\.(pdf|docx|txt)$/i.test(file.name), "Only PDF, DOCX, or TXT files are supported")
  .refine(file => file.size > 0, "The file is empty")
  .refine(file => file.size <= 10 * 1024 * 1024, "File must be 10 MB or smaller");

export const idSchema = z.uuid();

export function validationMessage(error: z.ZodError): string {
  return error.issues.map(issue => issue.message).join(" · ");
}
