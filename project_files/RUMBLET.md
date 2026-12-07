# Rumblet: A mini query engine
> **rum·blet** `/ˈrʌm.blət/` *(n.)* — **1.** A small, local [Rumble](https://rumbledb.org/). **2.** A query engine in fun-sized form *(see also: booklet, droplet, piglet)*.

The goal of this project is to build a local query engine, which will be a toy version of Rumble, and practice [Spec-driven development](https://www.ibm.com/think/topics/spec-driven-development) along the way.

The behavior of your engine is defined by two specifications (spec files) which are provided to you. They cover a subset of Rumble's features:

- [Mini Data Model](specs/mini-data-model.html): specifies which values the engine supports.
- [Mini Query Language](specs/mini-query-language.html): specifies which queries are valid, how they evaluate, how results are printed, and how errors are classified.

## Implementation Details

Your engine should read a query, turn it into a plan made of iterators, and run that plan locally to produce a sequence of results. This design is a simpler version of Rumble's iterator-based execution architecture.

<p align="center">
  <img src="reference/flow.png" alt="Query Execution Pipeline" width="500" />
</p>

Rumble is written in Java, but you are free to use any language. 

It is highly recommended to use a parsing library so you can simply define the required grammar for the parser and spend more time on how queries are evaluated. Rumble uses [ANTLR](https://www.antlr.org/), but you are free to use any other parsing library that works for you. If your codebase is in Python, [Lark](https://github.com/lark-parser/lark/) is another good alternative. 

## Suggested Workflow

Start by asking your agent to read both specs and the supplied tests. Have it summarize the required behavior, identify which features are optional, and flag anything that seems unclear before it writes code.

It is best to work in small increments. Ask the agent to implement one coherent part at a time, run the relevant tests after each change, and review what it changed before moving on. Avoid asking it to build the entire query engine in one step; small increments make it easier to find and correct misinterpretations.

Spend time on the foundations before adding many language features. The initial choices affect nearly everything that follows:

- Establish a simple end-to-end path from query text, through parsing and evaluation, to a printed result. Try a small query through the whole path before building more features.
- Keep model values distinct from query sequences. A sequence may be empty or contain multiple values; `null` is one value, and an array is also one value.
- Decide how your implementation represents and reports static and dynamic errors so later features can use the distinction consistently.
- Since this project uses runtime iterators, get their basic lifecycle and composition working before building complex operators. In particular, check how iterators open, produce values, reach exhaustion, close, and reset.

Once these foundations are reliable, language features can be added incrementally on top of them.

## Ambiguities in the Specs

Although we have tried to make the specs as clear as possible, you or your agent may still encounter an ambiguity. If you want to keep coding, ask the agent to choose the simplest reasonable interpretation and proceed. Remember to update the spec to record that interpretation. 

If you think a major change should be made to a spec, please let us know so we can consider it for a future iteration. The same applies if an interpretation conflicts with the supplied tests.

## Tests

Use the provided query corpus to check your implementation. See [TESTS.md](TESTS.md) for its contents, organization, and guidance on checking cases.

Run the numbered feature folders in ascending order: `required` suites first,
then `optional` suites.  The order matters because later test cases may also rely on features covered by earlier test cases.

## Reference

- [Rumble: Data Independence for Large Messy Data Sets](reference/Rumble.pdf). If you need it, the Rumble paper can provide more context on the architecture and how a parsed query becomes a tree of runtime iterators.
- [github.com/RumbleDB/rumble](https://github.com/RumbleDB/rumble). You can go through the Rumble codebase and use it as an inspiration for your own choices, or ask an agent how the original implementation handles something.
