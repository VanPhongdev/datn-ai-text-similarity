import { useEffect, useState } from 'react';
import { api, multipart, query } from '../services/api';

export function useData(path, revision = 0, loader = api) {
  const [state, setState] = useState({ loading: Boolean(path) });
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    setState({ loading: true, path, revision });
    loader(path, { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setState({ path, revision, data, receivedAt: Date.now() }); })
      .catch(error => { if (!controller.signal.aborted) setState({ path, revision, error }); });
    return () => controller.abort();
  }, [path, revision, loader]);
  if (!path) return {};
  return state.path === path && state.revision === revision ? state : { loading: true };
}

export function useListPage(path, page, filters = {}, revision = 0, pageSize = 25) {
  const state = useData(path + query({ ...filters, limit: pageSize + 1, offset: page * pageSize }), revision);
  return { ...state, rows: state.data?.slice(0, pageSize) ?? [], hasNext: state.data?.length > pageSize };
}

export function useAction() {
  const [state, setState] = useState({});
  return {
    ...state,
    clear: () => setState({}),
    run: async (operation, message) => {
      setState({ busy: true });
      try {
        const value = await operation();
        setState({ message });
        return value;
      } catch (error) {
        setState({ error });
        return undefined;
      }
    },
  };
}

export function useFilePreview(validate) {
  const [file, setFile] = useState(null);
  const [state, setState] = useState({});
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    if (!file) return;
    const message = validate?.(file);
    if (message) {
      setState({ file, error: new Error(message) });
      return;
    }
    const controller = new AbortController();
    setState({ loading: true, file });
    api('/files/preview', { method: 'POST', body: multipart([['file', file]]), signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setState({ data, file }); })
      .catch(error => { if (!controller.signal.aborted) setState({ error, file }); });
    return () => controller.abort();
  }, [file, revision, validate]);
  const retry = () => setRevision(value => value + 1);
  return { file, setFile, retry, ...(file ? (state.file === file ? state : { loading: true }) : {}) };
}

