from analyzers.syntax import check_syntax

tests = [
    ("C", "int main(void) { return 0; }"),
    ("C", 'int main(void) { printf("Hello") return 0; }'),
    ("C++", '#include <iostream>\nint main() { std::cout << "Hello"; return 0; }'),
    ("C++", 'int main() { cout << "Hello" return 0; }')
]

for language, code in tests:
    print("\nLanguage:", language)
    print("Code:", code)

    result = check_syntax(language, code)

    print("Supported:", result["supported"])
    print("Issues:", result["issues"])
