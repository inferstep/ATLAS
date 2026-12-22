// The predicted diff a permission prompt can show: which tools name a path,
// and what the post-state is for each of them.
//
// Tables, because every case in a table is the same question asked with other
// arguments: given this tool and these args, which path; and given this tool,
// these args and this local file, what diff — or none, which is what an
// unpredictable call gets.
package com.inferstep.atlas.session

import com.inferstep.atlas.protocol.AtlasJson
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.Arguments
import org.junit.jupiter.params.provider.MethodSource

class EditPreviewTest {
    @ParameterizedTest(name = "{0}")
    @MethodSource("targets")
    fun `names the path of a file-edit tool, and null for anything else`(
        name: String,
        tool: String,
        argsJson: String,
        want: String?,
    ) {
        assertEquals(want, editTargetPath(tool, AtlasJson.parseToJsonElement(argsJson)), name)
    }

    @ParameterizedTest(name = "{1}: {0}")
    @MethodSource("predictions")
    fun `predicts the change a file-edit call will make, or none when it cannot`(
        name: String,
        tool: String,
        argsJson: String,
        current: String?,
        want: EditPrediction?,
    ) {
        val args = AtlasJson.parseToJsonElement(argsJson)

        assertEquals(want, predictEdit(tool, args, current), "$tool: $name")
    }

    companion object {
        @JvmStatic
        fun targets(): List<Arguments> =
            listOf(
                Arguments.of(
                    "write_file",
                    "write_file",
                    """{"path":"a.py","content":"x"}""",
                    "a.py",
                ),
                Arguments.of("edit_file", "edit_file", """{"path":"a.py"}""", "a.py"),
                Arguments.of(
                    "delete_file names a path, but is not a file edit",
                    "delete_file",
                    """{"path":"a.py"}""",
                    null,
                ),
                Arguments.of("no args at all", "write_file", "null", null),
                Arguments.of("a path that is not a string", "write_file", """{"path":42}""", null),
            )

        @JvmStatic
        fun predictions(): List<Arguments> =
            listOf(
                // write_file: exact, the file on disk (or nothing) against the new content.
                Arguments.of(
                    "a new file shows empty on the left and its content on the right",
                    "write_file",
                    """{"path":"new.py","content":"x = 1\n"}""",
                    null,
                    EditPrediction(
                        "new.py",
                        EditPredictionKind.FILE,
                        "",
                        "x = 1\n",
                        false,
                        "new file",
                    ),
                ),
                Arguments.of(
                    "an existing file shows the old content against the new",
                    "write_file",
                    """{"path":"a.py","content":"new"}""",
                    "old",
                    EditPrediction("a.py", EditPredictionKind.FILE, "old", "new", false),
                ),
                Arguments.of(
                    "a missing content field is not previewable",
                    "write_file",
                    """{"path":"a.py"}""",
                    "old",
                    null,
                ),
                // edit_file: splices old_str, or falls back to a snippet.
                Arguments.of(
                    "a unique old_str is an exact single-occurrence replacement",
                    "edit_file",
                    """{"path":"a.txt","old_str":"aa","new_str":"bb"}""",
                    "aa x cc",
                    EditPrediction("a.txt", EditPredictionKind.FILE, "aa x cc", "bb x cc", false),
                ),
                Arguments.of(
                    "two matches without replace_all is approximate — ATLAS rejects it",
                    "edit_file",
                    """{"path":"a.txt","old_str":"aa","new_str":"bb"}""",
                    "aa x aa",
                    EditPrediction(
                        "a.txt",
                        EditPredictionKind.FILE,
                        "aa x aa",
                        "bb x aa",
                        true,
                        "old_str matches 2 locations — ATLAS needs a unique match and " +
                            "will reject this edit (showing the first occurrence)",
                    ),
                ),
                Arguments.of(
                    "replace_all replaces every occurrence",
                    "edit_file",
                    """{"path":"a.txt","old_str":"aa","new_str":"bb","replace_all":true}""",
                    "aa x aa",
                    EditPrediction("a.txt", EditPredictionKind.FILE, "aa x aa", "bb x bb", false),
                ),
                Arguments.of(
                    "replace_all as the string \"true\" is no boolean: one replacement, approximate",
                    "edit_file",
                    """{"path":"a.txt","old_str":"aa","new_str":"bb","replace_all":"true"}""",
                    "aa x aa",
                    EditPrediction(
                        "a.txt",
                        EditPredictionKind.FILE,
                        "aa x aa",
                        "bb x aa",
                        true,
                        "old_str matches 2 locations — ATLAS needs a unique match and " +
                            "will reject this edit (showing the first occurrence)",
                    ),
                ),
                Arguments.of(
                    "new_str is spliced literally, with no \$-pattern semantics",
                    "edit_file",
                    """{"path":"a.txt","old_str":"X","new_str":"${'$'}& ${'$'}' ${'$'}1"}""",
                    "a X b",
                    EditPrediction(
                        "a.txt",
                        EditPredictionKind.FILE,
                        "a X b",
                        "a \$& \$' \$1 b",
                        false,
                    ),
                ),
                Arguments.of(
                    "old_str not found: a snippet diff plus the note",
                    "edit_file",
                    """{"path":"a.txt","old_str":"zz","new_str":"bb"}""",
                    "aa x aa",
                    EditPrediction(
                        "a.txt",
                        EditPredictionKind.SNIPPET,
                        "zz",
                        "bb",
                        true,
                        "old_str not found in the file — showing old_str vs new_str " +
                            "(ATLAS will reject this edit)",
                    ),
                ),
                Arguments.of(
                    "file missing locally: a snippet diff plus the workspace note",
                    "edit_file",
                    """{"path":"a.txt","old_str":"zz","new_str":"bb"}""",
                    null,
                    EditPrediction(
                        "a.txt",
                        EditPredictionKind.SNIPPET,
                        "zz",
                        "bb",
                        true,
                        "target file not found in this workspace — showing old_str vs new_str",
                    ),
                ),
            )
    }
}
