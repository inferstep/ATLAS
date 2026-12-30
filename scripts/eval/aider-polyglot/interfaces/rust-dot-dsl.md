# Interface that the tests use

The tests use the crate `dot_dsl` with these modules, types and methods:

```rust
pub mod graph {
    pub struct Graph {
        pub nodes: Vec<Node>,
        pub edges: Vec<Edge>,
        pub attrs: HashMap<String, String>,
    }

    impl Graph {
        pub fn new() -> Self;
        pub fn with_nodes(self, nodes: &[Node]) -> Self;
        pub fn with_edges(self, edges: &[Edge]) -> Self;
        pub fn with_attrs(self, attrs: &[(&str, &str)]) -> Self;
        pub fn node(&self, name: &str) -> Option<&Node>;
    }

    pub mod graph_items {
        pub mod node {
            #[derive(Clone, Debug, PartialEq)]
            pub struct Node { /* private fields */ }

            impl Node {
                pub fn new(name: &str) -> Self;
                pub fn with_attrs(self, attrs: &[(&str, &str)]) -> Self;
                pub fn attr(&self, name: &str) -> Option<&str>;
            }
        }

        pub mod edge {
            #[derive(Clone, Debug, PartialEq)]
            pub struct Edge { /* private fields */ }

            impl Edge {
                pub fn new(from: &str, to: &str) -> Self;
                pub fn with_attrs(self, attrs: &[(&str, &str)]) -> Self;
                pub fn attr(&self, name: &str) -> Option<&str>;
            }
        }
    }
}
```

`HashMap` is `std::collections::HashMap`. An attribute is a pair of a name and a value.
