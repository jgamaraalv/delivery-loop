# Technology-specific architectural patterns

For each detected (or user-named) technology stack, document the stack-specific architectural
patterns as a dedicated blueprint section. Cover only the stacks actually present.

## .NET

- Host and application model implementation
- Middleware pipeline organization
- Framework service integration patterns
- ORM and data access approaches
- API implementation patterns (controllers, minimal APIs, etc.)
- Dependency injection container configuration

## Java

- Application container and bootstrap process
- Dependency injection framework usage (Spring, CDI, etc.)
- AOP implementation patterns
- Transaction boundary management
- ORM configuration and usage patterns
- Service implementation patterns

## React

- Component composition and reuse strategies
- State management architecture
- Side effect handling patterns
- Routing and navigation approach
- Data fetching and caching patterns
- Rendering optimization strategies

## Angular

- Module organization strategy
- Component hierarchy design
- Service and dependency injection patterns
- State management approach
- Reactive programming patterns
- Route guard implementation

## Python

- Module organization approach
- Dependency management strategy
- OOP vs. functional implementation patterns
- Framework integration patterns
- Asynchronous programming approach

For stacks not listed here (Node.js, Flutter, etc.), derive an equivalent checklist from the
same concerns: bootstrap/host model, dependency injection or composition, data access,
API/UI implementation patterns, and async/concurrency approach.
