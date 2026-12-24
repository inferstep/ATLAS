package ledger

import "testing"

func TestDefinedNames(t *testing.T) {
	python := `"""A module.
def in_a_string(): pass
"""
import os  # def in_a_comment

URL = "https://example.com/#part"

def total(rows):
    def inner():
        pass
    return '''
def in_another_string():
    pass
'''

async def fetch(): pass

@dataclass
class Row(Base):
    def method(self): pass

def total(rows): pass
`
	expect(t, DefinedNames("shop/report.py", python), []string{"total", "fetch", "Row"})
	expect(t, DefinedNames("report.rb", "def total\nend\n"), []string(nil))
	expect(t, DefinedNames("empty.py", ""), []string(nil))
}
