import assert from "node:assert/strict";
import { test } from "node:test";
import { fileSchema, idSchema, loginSchema, questionSchema, registerSchema } from "../src/lib/validation.ts";

test("registration rejects weak credentials and normalizes valid input", () => {
  assert.equal(registerSchema.safeParse({ display_name: "A", email: "bad", password: "weak" }).success, false);
  const result = registerSchema.parse({ display_name: " Alice ", email: "ALICE@EXAMPLE.COM", password: "StrongPassword42!" });
  assert.equal(result.display_name, "Alice");
  assert.equal(result.email, "alice@example.com");
  assert.equal(loginSchema.safeParse({ email: "alice@example.com", password: "" }).success, false);
});

test("question and identifier validation rejects malformed input", () => {
  assert.equal(questionSchema.safeParse("  ").success, false);
  assert.equal(questionSchema.safeParse("hello\u0000world").success, false);
  assert.equal(questionSchema.parse("  What is the API?  "), "What is the API?");
  assert.equal(idSchema.safeParse("../../other-user").success, false);
});

test("upload validation accepts supported files within the limit", () => {
  assert.equal(fileSchema.safeParse(new File(["text"], "guide.txt")).success, true);
  assert.equal(fileSchema.safeParse(new File(["text"], "malware.exe")).success, false);
  assert.equal(fileSchema.safeParse(new File([], "empty.pdf")).success, false);
});
