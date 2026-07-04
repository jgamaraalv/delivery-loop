# Blueprint document structure — core sections

The always-on outline of `Project_Architecture_Blueprint.md`. Work through these in order.

## 1. Architecture Detection and Analysis

When auto-detecting (the default), identify all technology stacks and frameworks by examining:

- Project and configuration files
- Package dependencies and import statements
- Framework-specific patterns and conventions
- Build and deployment configurations

Determine the architectural pattern(s) by analyzing:

- Folder organization and namespacing
- Dependency flow and component boundaries
- Interface segregation and abstraction patterns
- Communication mechanisms between components

When the user names a stack or pattern, focus the analysis there instead and document how that
architecture is implemented.

## 2. Architectural Overview

- Provide a clear, concise explanation of the overall architectural approach
- Document the guiding principles evident in the architectural choices
- Identify architectural boundaries and how they're enforced
- Note any hybrid architectural patterns or adaptations of standard patterns

## 3. Architecture Visualization

With diagrams (C4 by default; UML/Flow/Component if asked), create them at multiple levels:

- High-level architectural overview showing major subsystems
- Component interaction diagrams showing relationships and dependencies
- Data flow diagrams showing how information moves through the system
- Ensure diagrams reflect the actual implementation, not theoretical patterns

If the user asked for no diagrams, describe the same relationships textually: subsystem
organization and boundaries, dependency directions, data flow and process sequences.

## 4. Core Architectural Components

For each architectural component discovered in the codebase:

- **Purpose and Responsibility**: primary function, business/technical concerns addressed,
  boundaries and scope limitations
- **Internal Structure**: organization of classes/modules, key abstractions and their
  implementations, design patterns utilized
- **Interaction Patterns**: how it communicates with others, interfaces exposed and consumed,
  dependency injection patterns, event publishing/subscription mechanisms
- **Evolution Patterns**: how it can be extended, variation points and plugin mechanisms,
  configuration and customization approaches

## 5. Architectural Layers and Dependencies

- Map the layer structure as implemented in the codebase
- Document the dependency rules between layers
- Identify abstraction mechanisms that enable layer separation
- Note any circular dependencies or layer violations
- Document dependency injection patterns used to maintain separation

## 6. Data Architecture

- Document domain model structure and organization
- Map entity relationships and aggregation patterns
- Identify data access patterns (repositories, data mappers, etc.)
- Document data transformation and mapping approaches
- Note caching strategies and implementations
- Document data validation patterns

## 7. Cross-Cutting Concerns Implementation

- **Authentication & Authorization**: security model implementation, permission enforcement
  patterns, identity management approach, security boundary patterns
- **Error Handling & Resilience**: exception handling patterns, retry and circuit breaker
  implementations, fallback and graceful degradation strategies, error reporting and monitoring
- **Logging & Monitoring**: instrumentation patterns, observability implementation, diagnostic
  information flow, performance monitoring approach
- **Validation**: input validation strategies, business rule validation, validation
  responsibility distribution, error reporting patterns
- **Configuration Management**: configuration source patterns, environment-specific strategies,
  secret management approach, feature flag implementation

## 8. Service Communication Patterns

- Document service boundary definitions
- Identify communication protocols and formats
- Map synchronous vs. asynchronous communication patterns
- Document API versioning strategies
- Identify service discovery mechanisms
- Note resilience patterns in service communication

## 9. Testing Architecture

- Document testing strategies aligned with the architecture
- Identify test boundary patterns (unit, integration, system)
- Map test doubles and mocking approaches
- Document test data strategies
- Note testing tools and frameworks integration

## 10. Deployment Architecture

- Document deployment topology derived from configuration
- Identify environment-specific architectural adaptations
- Map runtime dependency resolution patterns
- Document configuration management across environments
- Identify containerization and orchestration approaches
- Note cloud service integration patterns

## 11. Architecture Governance

- Document how architectural consistency is maintained
- Identify automated checks for architectural compliance
- Note architectural review processes evident in the codebase
- Document architectural documentation practices

## 12. Blueprint for New Development

Create a clear architectural guide for implementing new features:

- **Development Workflow**: starting points for different feature types, component creation
  sequence, integration steps with existing architecture, testing approach by layer
- **Implementation Templates**: base class/interface templates for key components, standard
  file organization for new components, dependency declaration patterns, documentation
  requirements
- **Common Pitfalls**: architecture violations to avoid, common architectural mistakes,
  performance considerations, testing blind spots

Close the document with when the blueprint was generated and recommendations for keeping it
updated as the architecture evolves.
