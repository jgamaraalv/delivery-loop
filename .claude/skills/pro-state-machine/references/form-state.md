# Form State with the FormData API

**Rule**: For multi-field and multi-step forms, prefer the native `FormData` API with
`useActionState` (and Server Actions where available) over a controlled `useState` per
field. Keep inputs uncontrolled, read values from `FormData` on submit, and validate the
whole payload at once with a schema (e.g. Zod) so invalid submissions are rejected before
they reach state.

This keeps per-keystroke re-renders out of the picture and gives you one validation
boundary at submit time rather than scattered field-level state.

## Further reading

- [React Docs: useActionState](https://react.dev/reference/react/useActionState)
- [Next.js: Server Actions and Mutations](https://nextjs.org/docs/app/building-your-application/data-fetching/server-actions-and-mutations)
- [Zod Documentation](https://zod.dev/)
- [MDN: FormData API](https://developer.mozilla.org/en-US/docs/Web/API/FormData)
