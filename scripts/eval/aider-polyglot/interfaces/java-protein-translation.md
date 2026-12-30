# Interface that the tests use

A codon that is not in the table, or an incomplete codon, causes an `IllegalArgumentException` with this exact message: `Invalid codon`
The method checks only the codons before the first stop codon.
