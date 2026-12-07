#pragma once
// A small JSON reader for balance files such as data/combat_rules.json (ADR-0007).
//
// simcore takes no third-party dependencies, and the data files only need plain JSON (RFC 8259), so
// this is a minimal DOM: objects keep their keys in file order (a vector, never a hash map), and
// numbers keep their source text so the caller converts them with std::from_chars, which ignores the C
// locale (the same text gives the same bits on every machine).
//
// Value checks (types, ranges, enum spellings) are the caller's job; this only checks syntax.

#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace simcore {

struct JsonValue {
    enum class Kind : std::uint8_t { Null, Bool, Number, String, Array, Object };
    Kind kind = Kind::Null;
    bool boolean = false;
    std::string text; // Number: the literal as written; String: the decoded UTF-8 value
    std::vector<JsonValue> items;
    std::vector<std::pair<std::string, JsonValue>> members; // file order; duplicate keys are a parse error

    // The member called `key`, or null if this is not an object or has no such key.
    const JsonValue* find(std::string_view key) const;
};

// Parses one JSON document (a UTF-8 BOM is skipped). On error returns nullopt and sets `error` to
// "line N: message". Nesting deeper than 64 levels is rejected.
std::optional<JsonValue> parseJson(std::string_view text, std::string& error);

} // namespace simcore
